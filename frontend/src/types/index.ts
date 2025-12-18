export interface User {
  id: string;
  name: string;
  email: string;
  phone: string;
  avatar?: string;
  role: "parent" | "child" | "grandparent" | "admin";
  token?: string;
}

export interface Transaction {
  id: string;
  user_id: string;
  transaction_type: "income" | "expense" | "transfer";
  amount: number;
  category_id: string;
  category_name?: string;  // Category name from API for display
  account_id?: string;
  description: string;
  transaction_date: string;
  posted_at: string;
  merchant_name?: string;
  notes?: string;
  location?: string;
  category_source?: string;
  currency?: string;
  merchant_id?: string;
  tags?: Record<string, unknown>;
  ml_confidence?: number;
  is_recurring?: boolean;
  is_pending?: boolean;
  is_verified?: boolean;
  created_at: string;
  updated_at: string;
}

export interface Budget {
  id: string;
  category_id: string;
  category_name: string;
  name?: string;
  amount: number;
  spent: number;
  period_type: 'weekly' | 'monthly' | 'yearly';
  start_date: string;
  end_date: string;
  alert_threshold?: number;
  status?: string;
  description?: string;
  created_at?: string;
  updated_at?: string;
}

export interface Goal {
  id: string;
  user_id: string;
  name: string;
  target_amount: number;
  current_amount: number;
  monthly_target?: number;
  target_date?: string;
  category?: string;
  achieved: boolean;
  created_at?: string;
  updated_at?: string;
}

export interface FamilyMember {
  id: string;
  name: string;
  role: string;
  permission: "view" | "edit" | "admin";
  avatar?: string;
}

export interface Insight {
  id: string;
  type: "info" | "warning" | "success";
  title: string;
  description: string;
}

export interface FileAttachment {
  id: string;
  name: string;
  size: number;
  type: string;
}

export interface AgentActivity {
  agent: string;
  status: 'thinking' | 'processing' | 'completed' | 'error';
  description: string;
  duration_ms?: number;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  timestamp: string;
  conversationId?: string;
  assistantMessageId?: string;
  userMessageId?: string;
  modelUsed?: string;
  avatarUrl?: string;
  agentChain?: string[];
  agentActivities?: AgentActivity[];
  intentDetected?: string;
  processingTimeMs?: number;
  citations?: Array<{
    doc_id: string;
    title: string;
    content: string;
    score: number;
    url?: string;
    page?: number;
  }>;
  confidence?: number;
  helpfulRating?: number;
  attachments?: FileAttachment[];
}

export interface ConversationSummary {
  conversation_id: string;
  title: string;
  last_message_preview: string;
  last_message_at: string | null;
  created_at: string | null;
}

export interface ConversationDetail {
  conversation_id: string;
  title: string;
  messages: ConversationMessage[];
}

export interface ConversationMessage {
  id: string;
  message_type: "user" | "assistant" | "system";
  content: string;
  created_at: string | null;
  ai_model_used?: string | null;
  confidence_score?: number | null;
  helpful_rating?: number | null;
  user_feedback?: string | null;
}

export interface FeedbackPayload {
  rating: "up" | "down";
  comment?: string;
  categories?: string[];
}
