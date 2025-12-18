/**
 * API Client for FinSight Backend Services
 * Handles all communication with microservices
 */
import axios, { AxiosInstance } from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8007';

class APIClient {
  private client: AxiosInstance;

  constructor() {
    this.client = axios.create({
      baseURL: API_BASE_URL,
      timeout: 30000,
      headers: {
        'Content-Type': 'application/json',
      },
    });

    // Request interceptor for auth tokens
    this.client.interceptors.request.use((config) => {
      const token = localStorage.getItem('access_token');
      if (token) {
        config.headers.Authorization = `Bearer ${token}`;
      }
      return config;
    });

    // Response interceptor for error handling
    this.client.interceptors.response.use(
      (response) => response,
      (error) => {
        console.error('API Error:', error);
        throw error;
      }
    );
  }

  // ================== Education Q&A Endpoints ==================

  async askQuestion(question: string, context?: any, sessionId?: string) {
    const response = await this.client.post('/education/ask', {
      question,
      context,
      session_id: sessionId,
    });
    return response.data;
  }

  async* askQuestionStreaming(question: string, context?: any, sessionId?: string) {
    const response = await fetch(`${API_BASE_URL}/education/ask/stream`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${localStorage.getItem('access_token') || ''}`,
      },
      body: JSON.stringify({
        question,
        context,
        session_id: sessionId,
      }),
    });

    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }

    const reader = response.body?.getReader();
    const decoder = new TextDecoder();

    if (!reader) {
      throw new Error('No reader available');
    }

    try {
      while (true) {
        const { done, value } = await reader.read();

        if (done) break;

        const chunk = decoder.decode(value);
        const lines = chunk.split('\n');

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            const data = line.substring(6);
            if (data.trim()) {
              try {
                const parsed = JSON.parse(data);
                yield parsed;
              } catch (e) {
                console.error('Failed to parse SSE data:', data);
              }
            }
          }
        }
      }
    } finally {
      reader.releaseLock();
    }
  }

  async submitFeedback(feedback: {
    session_id: string;
    rating: number;
    helpful?: boolean;
    accuracy_rating?: number;
    citation_quality?: number;
    comments?: string;
  }) {
    const response = await this.client.post('/education/feedback', feedback);
    return response.data;
  }

  // ================== Content Management Endpoints ==================

  async getContent(params?: {
    category?: string;
    search?: string;
    limit?: number;
    offset?: number;
  }) {
    const response = await this.client.get('/education/content', { params });
    return response.data;
  }

  async getContentDetail(contentId: string) {
    const response = await this.client.get(`/education/content/${contentId}`);
    return response.data;
  }

  async getTopics() {
    const response = await this.client.get('/education/topics');
    return response.data;
  }

  // ================== Document Upload Endpoints ==================

  async uploadDocument(file: File) {
    const formData = new FormData();
    formData.append('file', file);

    const response = await this.client.post('/education/documents/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
      timeout: 120000, // 2 minutes for large files
    });

    return response.data;
  }

  // ================== Admin Endpoints ==================

  async createContent(content: {
    title: string;
    content: string;
    category: string;
    source_citation: string;
    author?: string;
    publication_date?: string;
    external_url?: string;
  }) {
    const response = await this.client.post('/education/admin/content', content);
    return response.data;
  }
}

export const apiClient = new APIClient();
