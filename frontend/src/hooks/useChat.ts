import { useState, useCallback } from 'react';
import { ChatMessage } from '@/types';
import { sendMessage, getInitialMessages, sendFileMessage } from '@/services/assistantService';
import { submitFeedback } from '@/services/conversationService';

interface UseChatReturn {
  messages: ChatMessage[];
  conversationId: string | null;
  selectedModel: string;
  isLoading: boolean;
  sendChatMessage: (text: string) => Promise<void>;
  sendChatWithAttachments: (text: string, files: File[]) => Promise<void>;
  setSelectedModel: (model: string) => void;
  setMessages: (messages: ChatMessage[]) => void;
  setConversationId: (id: string | null) => void;
  sendFeedback: (messageId: string, rating: 'up' | 'down', comment?: string) => Promise<void>;
  clearMessages: () => void;
}

export function useChat(): UseChatReturn {
  const [messages, setMessages] = useState<ChatMessage[]>(getInitialMessages());
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [selectedModel, setSelectedModel] = useState<string>('deepseek-chat');
  const [isLoading, setIsLoading] = useState(false);

  const sendChatMessage = useCallback(async (text: string) => {
    if (!text.trim() || isLoading) return;

    const userMessage: ChatMessage = {
      id: Date.now().toString(),
      role: 'user',
      content: text,
      timestamp: new Date().toISOString(),
      conversationId: conversationId || undefined,
    };

    setMessages(prev => [...prev, userMessage]);
    setIsLoading(true);

    try {
      const response = await sendMessage({
        message: text,
        model: selectedModel,
        conversationId: conversationId || undefined,
        language: 'vi',
      });

      if (response.conversationId && !conversationId) {
        setConversationId(response.conversationId);
      }

      setMessages(prev => [...prev, response]);
    } catch (error) {
      console.error('Error sending message:', error);
      setMessages(prev => [
        ...prev,
        {
          id: Date.now().toString(),
          role: 'assistant',
          content: 'Xin lỗi, đã xảy ra lỗi. Vui lòng thử lại.',
          timestamp: new Date().toISOString(),
        },
      ]);
    } finally {
      setIsLoading(false);
    }
  }, [conversationId, selectedModel, isLoading]);

  const sendFeedback = useCallback(async (
    messageId: string,
    rating: 'up' | 'down',
    comment?: string
  ) => {
    if (!conversationId) return;

    try {
      const result = await submitFeedback(conversationId, messageId, {
        rating,
        comment,
      });

      setMessages(prev =>
        prev.map(msg =>
          msg.id === messageId || msg.assistantMessageId === messageId
            ? { ...msg, helpfulRating: result.helpful_rating }
            : msg
        )
      );
    } catch (error) {
      console.error('Error submitting feedback:', error);
    }
  }, [conversationId]);

  const sendChatWithAttachments = useCallback(async (text: string, files: File[]) => {
    if ((!text.trim() && files.length === 0) || isLoading) return;

    const idBase = Date.now().toString();

    const userMessage: ChatMessage = {
      id: idBase,
      role: 'user',
      content: text || `📎 Đã tải lên: ${files[0]?.name || 'tài liệu'}`,
      timestamp: new Date().toISOString(),
      conversationId: conversationId || undefined,
      attachments: files.map((f, i) => ({
        id: `${idBase}-${i}`,
        name: f.name,
        size: f.size,
        type: f.type,
      })),
    };

    setMessages(prev => [...prev, userMessage]);
    setIsLoading(true);

    try {
      const response = await sendFileMessage({
        file: files[0],
        message: text,
        model: selectedModel,
        conversationId: conversationId || undefined,
        language: 'vi',
      });

      if (response.conversationId && !conversationId) {
        setConversationId(response.conversationId);
      }

      setMessages(prev => [...prev, response]);
    } catch (error) {
      console.error('Error sending file message:', error);
      setMessages(prev => [
        ...prev,
        {
          id: Date.now().toString(),
          role: 'assistant',
          content: 'Xin lỗi, đã xảy ra lỗi khi xử lý tài liệu. Vui lòng thử lại.',
          timestamp: new Date().toISOString(),
        },
      ]);
    } finally {
      setIsLoading(false);
    }
  }, [conversationId, selectedModel, isLoading]);

  const clearMessages = useCallback(() => {
    setMessages(getInitialMessages());
    setConversationId(null);
  }, []);

  return {
    messages,
    conversationId,
    selectedModel,
    isLoading,
    sendChatMessage,
    sendChatWithAttachments,
    setSelectedModel,
    setMessages,
    setConversationId,
    sendFeedback,
    clearMessages,
  };
}
