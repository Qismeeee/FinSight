import { useState, useEffect, useCallback } from 'react';
import { ConversationSummary, ChatMessage, ConversationMessage } from '@/types';
import {
  listConversations,
  getConversation,
  renameConversation as apiRenameConversation,
  deleteConversation as apiDeleteConversation,
} from '@/services/conversationService';

interface UseConversationsReturn {
  conversations: ConversationSummary[];
  selectedId: string | null;
  isLoading: boolean;
  error: string | null;
  select: (id: string) => Promise<ChatMessage[]>;
  createNew: () => void;
  rename: (id: string, newTitle: string) => Promise<boolean>;
  remove: (id: string) => Promise<boolean>;
  refresh: (search?: string) => Promise<void>;
  setSelectedId: (id: string | null) => void;
}

export function useConversations(): UseConversationsReturn {
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async (search?: string) => {
    setIsLoading(true);
    setError(null);
    try {
      const data = await listConversations(50, 0, search);
      setConversations(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load conversations');
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const select = useCallback(async (id: string): Promise<ChatMessage[]> => {
    setSelectedId(id);
    try {
      const conversation = await getConversation(id);
      return conversation.messages.map((msg: ConversationMessage) => ({
        id: msg.id,
        role: msg.message_type === 'user' ? 'user' : 'assistant' as const,
        content: msg.content,
        timestamp: msg.created_at || new Date().toISOString(),
        conversationId: conversation.conversation_id,
        assistantMessageId: msg.message_type === 'assistant' ? msg.id : undefined,
        confidence: msg.confidence_score || undefined,
        helpfulRating: msg.helpful_rating || undefined,
        modelUsed: msg.ai_model_used || undefined,
      }));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load conversation');
      return [];
    }
  }, []);

  const createNew = useCallback(() => {
    setSelectedId(null);
  }, []);

  const rename = useCallback(async (id: string, newTitle: string) => {
    try {
      await apiRenameConversation(id, newTitle);
      setConversations(prev =>
        prev.map(c =>
          c.conversation_id === id ? { ...c, title: newTitle } : c
        )
      );
      return true;
    } catch (err) {
      const errorMsg = err instanceof Error ? err.message : 'Failed to rename conversation';
      setError(errorMsg);
      console.error('Rename conversation error:', errorMsg);
      return false;
    }
  }, []);

  const remove = useCallback(async (id: string) => {
    try {
      await apiDeleteConversation(id);
      setConversations(prev => prev.filter(c => c.conversation_id !== id));
      if (selectedId === id) {
        setSelectedId(null);
      }
      return true;
    } catch (err) {
      const errorMsg = err instanceof Error ? err.message : 'Failed to delete conversation';
      setError(errorMsg);
      console.error('Delete conversation error:', errorMsg);
      return false;
    }
  }, [selectedId]);

  return {
    conversations,
    selectedId,
    isLoading,
    error,
    select,
    createNew,
    rename,
    remove,
    refresh,
    setSelectedId,
  };
}
