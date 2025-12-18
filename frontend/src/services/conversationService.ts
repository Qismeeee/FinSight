import { ConversationSummary, ConversationDetail, FeedbackPayload } from '@/types';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

const getAuthHeaders = (): Record<string, string> => {
  const token = localStorage.getItem('access_token');
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
  };
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }
  return headers;
};

export const listConversations = async (limit = 50, offset = 0, search?: string): Promise<ConversationSummary[]> => {
  const searchParam = search ? `&search=${encodeURIComponent(search)}` : '';
  const response = await fetch(
    `${API_BASE_URL}/api/v1/conversations?limit=${limit}&offset=${offset}${searchParam}`,
    {
      method: 'GET',
      headers: getAuthHeaders(),
    }
  );

  if (!response.ok) {
    if (response.status === 401) {
      localStorage.removeItem('access_token');
      window.location.href = '/login';
    }
    throw new Error(`Failed to fetch conversations: ${response.status}`);
  }

  return response.json();
};

export const exportConversationPDF = async (conversationId: string): Promise<Blob> => {
  const token = localStorage.getItem('access_token');
  const response = await fetch(
    `${API_BASE_URL}/api/v1/conversations/${conversationId}/export/pdf`,
    {
      method: 'GET',
      headers: {
        'Authorization': token ? `Bearer ${token}` : '',
      },
    }
  );

  if (!response.ok) {
    if (response.status === 401) {
      localStorage.removeItem('access_token');
      window.location.href = '/login';
    }
    throw new Error(`Failed to export conversation: ${response.status}`);
  }

  return response.blob();
};

export const getConversation = async (conversationId: string): Promise<ConversationDetail> => {
  const response = await fetch(
    `${API_BASE_URL}/api/v1/conversations/${conversationId}`,
    {
      method: 'GET',
      headers: getAuthHeaders(),
    }
  );

  if (!response.ok) {
    if (response.status === 404) {
      throw new Error('Conversation not found');
    }
    throw new Error(`Failed to fetch conversation: ${response.status}`);
  }

  return response.json();
};

export const createConversation = async (title?: string): Promise<{ conversation_id: string; title: string }> => {
  const response = await fetch(
    `${API_BASE_URL}/api/v1/conversations`,
    {
      method: 'POST',
      headers: getAuthHeaders(),
      body: JSON.stringify({ title }),
    }
  );

  if (!response.ok) {
    throw new Error(`Failed to create conversation: ${response.status}`);
  }

  return response.json();
};

export const renameConversation = async (
  conversationId: string,
  title: string
): Promise<{ conversation_id: string; title: string }> => {
  const response = await fetch(
    `${API_BASE_URL}/api/v1/conversations/${conversationId}`,
    {
      method: 'PATCH',
      headers: getAuthHeaders(),
      body: JSON.stringify({ title }),
    }
  );

  if (!response.ok) {
    throw new Error(`Failed to rename conversation: ${response.status}`);
  }

  return response.json();
};

export const deleteConversation = async (conversationId: string): Promise<void> => {
  const response = await fetch(
    `${API_BASE_URL}/api/v1/conversations/${conversationId}`,
    {
      method: 'DELETE',
      headers: getAuthHeaders(),
    }
  );

  if (!response.ok && response.status !== 204) {
    throw new Error(`Failed to delete conversation: ${response.status}`);
  }
};

export const submitFeedback = async (
  conversationId: string,
  messageId: string,
  feedback: FeedbackPayload
): Promise<{ message_id: string; helpful_rating: number }> => {
  const response = await fetch(
    `${API_BASE_URL}/api/v1/conversations/${conversationId}/messages/${messageId}/feedback`,
    {
      method: 'POST',
      headers: getAuthHeaders(),
      body: JSON.stringify(feedback),
    }
  );

  if (!response.ok) {
    throw new Error(`Failed to submit feedback: ${response.status}`);
  }

  return response.json();
};
