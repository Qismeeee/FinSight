import { apiRequest, BUDGET_API_URL } from "@/utils/api";

// Types
export interface RagStats {
  status: string;
  total_documents: number;
  total_chunks: number;
  embedding_model: string;
  vector_store_type: string;
  last_indexed?: string;
}

export interface IngestResponse {
  status: string;
  message: string;
  documents_processed?: number;
  chunks_created?: number;
}

export interface UserStats {
  totalUsers: number;
  activeToday: number;
  newThisWeek: number;
  avgTransactionsPerUser: number;
}

export interface ServiceHealth {
  name: string;
  status: "healthy" | "degraded" | "unhealthy";
  responseTime: number;
  lastCheck: string;
}

export interface RecentUser {
  id: string;
  email: string;
  name: string;
  createdAt: string;
  status: string;
  role: string;
}

export interface SystemAnalytics {
  databaseSize: string;
  transactionsTableSize: string;
  totalTransactions: number;
  totalBudgets: number;
  totalGoals: number;
}

export interface AdminTransaction {
  id: string;
  userId: string;
  userEmail: string;
  amount: number;
  transactionType: string;
  description: string;
  postedAt: string;
  categoryName: string;
  merchantName: string | null;
}

export interface AdminTransactionsResponse {
  transactions: AdminTransaction[];
  total: number;
  skip: number;
  limit: number;
}

// RAG Admin APIs (proxied through Budget service)
export const getRagStats = (): Promise<RagStats> =>
  apiRequest<RagStats>(`${BUDGET_API_URL}/admin/rag/stats`);

export const ingestDirectory = (directory: string): Promise<IngestResponse> =>
  apiRequest<IngestResponse>(
    `${BUDGET_API_URL}/admin/rag/ingest-directory?directory=${encodeURIComponent(directory)}`,
    { method: "POST" }
  );

export const uploadDocuments = async (files: FileList): Promise<IngestResponse> => {
  const formData = new FormData();
  Array.from(files).forEach((file) => formData.append("files", file));

  const token = localStorage.getItem("access_token");
  const response = await fetch(`${BUDGET_API_URL}/admin/rag/upload-documents`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
    body: formData,
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(error.detail || "Upload failed");
  }
  return response.json();
};

export const clearRag = (): Promise<{ status: string; message: string }> =>
  apiRequest<{ status: string; message: string }>(
    `${BUDGET_API_URL}/admin/rag/clear-rag`,
    { method: "POST" }
  );

// Admin Dashboard APIs
export const getUserStats = (): Promise<UserStats> =>
  apiRequest<UserStats>(`${BUDGET_API_URL}/admin/user-stats`);

export const getRecentUsers = (limit = 20): Promise<RecentUser[]> =>
  apiRequest<RecentUser[]>(`${BUDGET_API_URL}/admin/recent-users?limit=${limit}`);

export const getServiceHealth = (): Promise<ServiceHealth[]> =>
  apiRequest<ServiceHealth[]>(`${BUDGET_API_URL}/admin/service-health`);

export const getSystemAnalytics = (): Promise<SystemAnalytics> =>
  apiRequest<SystemAnalytics>(`${BUDGET_API_URL}/admin/system-analytics`);

export const getAdminTransactions = (params?: {
  skip?: number;
  limit?: number;
  userId?: string;
  categoryId?: string;
  startDate?: string;
  endDate?: string;
  search?: string;
}): Promise<AdminTransactionsResponse> => {
  const queryParams = new URLSearchParams();
  if (params?.skip) queryParams.append("skip", params.skip.toString());
  if (params?.limit) queryParams.append("limit", params.limit.toString());
  if (params?.userId) queryParams.append("user_id", params.userId);
  if (params?.categoryId) queryParams.append("category_id", params.categoryId);
  if (params?.startDate) queryParams.append("start_date", params.startDate);
  if (params?.endDate) queryParams.append("end_date", params.endDate);
  if (params?.search) queryParams.append("search", params.search);

  const url = `${BUDGET_API_URL}/admin/transactions${queryParams.toString() ? `?${queryParams}` : ""}`;
  return apiRequest<AdminTransactionsResponse>(url);
};
