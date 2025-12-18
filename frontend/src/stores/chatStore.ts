/**
 * Chat Store - Zustand store for chat state management
 */
import { create } from 'zustand';
import { Message } from '../components/Chatbot/ChatMessage';
import { apiClient } from '../services/api';
import { useUserStore } from './userStore';

interface ChatStore {
  messages: Message[];
  isLoading: boolean;
  sessionId: string | null;
  error: string | null;

  addMessage: (message: Message) => void;
  clearMessages: () => void;
  setLoading: (loading: boolean) => void;
  setError: (error: string | null) => void;
  setSessionId: (sessionId: string) => void;

  sendMessage: (question: string) => Promise<void>;
  sendStreamingMessage: (
    question: string,
    onChunk: (chunk: any) => void
  ) => Promise<void>;
}

export const useChatStore = create<ChatStore>((set, get) => ({
  messages: [],
  isLoading: false,
  sessionId: null,
  error: null,

  addMessage: (message) => {
    set((state) => ({
      messages: [...state.messages, message],
    }));
  },

  clearMessages: () => {
    set({ messages: [], sessionId: null, error: null });
  },

  setLoading: (loading) => {
    set({ isLoading: loading });
  },

  setError: (error) => {
    set({ error });
  },

  setSessionId: (sessionId) => {
    set({ sessionId });
  },

  sendMessage: async (question) => {
    const { sessionId } = get();
    const { userContext } = useUserStore.getState();

    set({ isLoading: true, error: null });

    try {
      const response = await apiClient.askQuestion(
        question,
        userContext,
        sessionId || undefined
      );

      // Update session ID
      if (response.session_id) {
        set({ sessionId: response.session_id });
      }

      // Add assistant message
      const assistantMessage: Message = {
        id: Date.now().toString(),
        role: 'assistant',
        content: response.answer,
        citations: response.citations,
        confidence_score: response.confidence_score,
        related_topics: response.related_topics,
        timestamp: new Date(),
      };

      set((state) => ({
        messages: [...state.messages, assistantMessage],
      }));
    } catch (error: any) {
      set({ error: error.message || 'Failed to send message' });
      throw error;
    } finally {
      set({ isLoading: false });
    }
  },

  sendStreamingMessage: async (question, onChunk) => {
    const { sessionId } = get();
    const { userContext } = useUserStore.getState();

    set({ isLoading: true, error: null });

    try {
      const stream = apiClient.askQuestionStreaming(
        question,
        userContext,
        sessionId || undefined
      );

      for await (const chunk of stream) {
        onChunk(chunk);

        // Update session ID if received
        if (chunk.type === 'session_id') {
          set({ sessionId: chunk.content });
        }
      }
    } catch (error: any) {
      set({ error: error.message || 'Failed to stream message' });
      throw error;
    } finally {
      set({ isLoading: false });
    }
  },
}));
