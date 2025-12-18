import { ChatMessage } from '@/types';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

interface SendFileMessageOptions {
  file: File;
  message?: string;
  model?: string;
  conversationId?: string;
  language?: string;
}

export const getInitialMessages = (): ChatMessage[] => {
  return [
    {
      id: '1',
      role: 'assistant',
      content: 'Xin chào! Tôi là trợ lý tài chính AI của FinSight. Tôi có thể giúp bạn lập ngân sách, kế hoạch tiết kiệm, chuẩn bị cho Tết và nhiều hơn nữa. Bạn cần tôi giúp gì hôm nay?',
      timestamp: new Date().toISOString(),
    },
  ];
};

interface SendMessageOptions {
  message: string;
  model?: string;
  conversationId?: string;
  sessionId?: string;
  language?: string;
}

interface AgentActivity {
  agent: string;
  status: 'thinking' | 'processing' | 'completed' | 'error';
  description: string;
  duration_ms?: number;
}

interface ChatApiResponse {
  response: string;
  trace_id: string;
  conversation_id: string;
  assistant_message_id: string;
  user_message_id?: string;
  agent_chain: string[];
  agent_activities?: AgentActivity[];
  confidence: number;
  processing_time_ms: number;
  model_used?: string;
  intent_detected?: string;
  citations?: Array<{
    source: string;
    url?: string;
    title?: string;
    relevance_score?: number;
    page?: number;
    content?: string;
  }>;
}

export const sendMessage = async (
  messageOrOptions: string | SendMessageOptions,
  model?: string
): Promise<ChatMessage> => {
  const options: SendMessageOptions = typeof messageOrOptions === 'string'
    ? { message: messageOrOptions, model }
    : messageOrOptions;

  try {
    const token = localStorage.getItem('access_token');
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
    };

    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
    }

    const response = await fetch(`${API_BASE_URL}/chat`, {
      method: 'POST',
      headers,
      body: JSON.stringify({
        message: options.message,
        session_id: options.sessionId,
        conversation_id: options.conversationId,
        language: options.language || 'vi',
        context: {
          model_id: options.model || 'deepseek-chat'
        }
      }),
    });

    if (!response.ok) {
      if (response.status === 401 || response.status === 403) {
        localStorage.removeItem('access_token');
        localStorage.removeItem('refresh_token');
        window.location.href = '/login';
        throw new Error('Session expired or unauthorized. Please login again.');
      }
      throw new Error(`HTTP error! status: ${response.status}`);
    }

    const data: ChatApiResponse = await response.json();

    return {
      id: data.assistant_message_id || Date.now().toString(),
      role: 'assistant',
      content: data.response,
      timestamp: new Date().toISOString(),
      conversationId: data.conversation_id,
      assistantMessageId: data.assistant_message_id,
      userMessageId: data.user_message_id,
      modelUsed: data.model_used,
      agentChain: data.agent_chain,
      agentActivities: data.agent_activities,
      intentDetected: data.intent_detected,
      processingTimeMs: data.processing_time_ms,
      citations: data.citations?.map(c => ({
        doc_id: c.source,
        title: c.title || c.source,
        content: c.content || '',
        score: c.relevance_score || 0,
        url: c.url,
        page: c.page
      })),
      confidence: data.confidence
    };
  } catch (error) {
    console.error('Error calling chat API:', error);

    let errorMessage = 'Xin lỗi, tôi đang gặp sự cố kết nối. Vui lòng thử lại sau.';

    if (error instanceof Error) {
      if (error.message.includes('429')) {
        errorMessage = 'Xin lỗi, hệ thống đang nhận quá nhiều yêu cầu. Vui lòng đợi một vài giây rồi thử lại.';
      } else if (error.message.includes('500')) {
        errorMessage = 'Xin lỗi, hệ thống AI đang tạm thời gặp sự cố. Chúng tôi đang khắc phục và sẽ sớm hoạt động lại.';
      } else if (error.message.includes('404')) {
        errorMessage = 'Xin lỗi, không tìm thấy dịch vụ tư vấn. Vui lòng tải lại trang và thử lại.';
      } else if (error.message.includes('403')) {
        errorMessage = 'Phiên đăng nhập đã hết hạn hoặc bạn không có quyền truy cập. Vui lòng đăng nhập lại.';
      }
    }

    return {
      id: Date.now().toString(),
      role: 'assistant',
      content: errorMessage,
      timestamp: new Date().toISOString(),
    };
  }
};

export const sendFileMessage = async (
  options: SendFileMessageOptions
): Promise<ChatMessage> => {
  const token = localStorage.getItem('access_token');
  const headers: Record<string, string> = {};
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const form = new FormData();
  form.append('file', options.file);
  if (options.message) form.append('message', options.message);
  if (options.conversationId) form.append('conversation_id', options.conversationId);
  form.append('language', options.language || 'vi');

  try {
    const response = await fetch(`${API_BASE_URL}/chat/file`, {
      method: 'POST',
      headers,
      body: form,
    });

    if (!response.ok) {
      if (response.status === 401) {
        localStorage.removeItem('access_token');
        localStorage.removeItem('refresh_token');
        window.location.href = '/login';
        throw new Error('Session expired');
      }
      if (response.status === 415) {
        throw new Error('Định dạng file không được hỗ trợ. Cho phép: PDF, JPG, PNG, CSV, Excel');
      }
      if (response.status === 413) {
        throw new Error('File quá lớn. Tối đa 10MB');
      }
      throw new Error(`HTTP error! status: ${response.status}`);
    }

    const data: ChatApiResponse = await response.json();

    return {
      id: data.assistant_message_id || Date.now().toString(),
      role: 'assistant',
      content: data.response,
      timestamp: new Date().toISOString(),
      conversationId: data.conversation_id,
      assistantMessageId: data.assistant_message_id,
      userMessageId: data.user_message_id,
      modelUsed: data.model_used,
      citations: data.citations?.map(c => ({
        doc_id: c.source,
        title: c.title || c.source,
        content: c.content || '',
        score: c.relevance_score || 0,
        url: c.url,
        page: c.page
      })),
      confidence: data.confidence
    };
  } catch (error) {
    console.error('Error calling chat/file API:', error);
    
    let errorMessage = 'Xin lỗi, không thể xử lý tài liệu. Vui lòng thử lại.';
    if (error instanceof Error) {
      errorMessage = error.message;
    }

    return {
      id: Date.now().toString(),
      role: 'assistant',
      content: errorMessage,
      timestamp: new Date().toISOString(),
    };
  }
};
