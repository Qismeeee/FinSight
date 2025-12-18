import { Transaction } from "@/types";
import { API_BASE_URL, apiRequest } from "@/utils/api";

export interface TransactionListResponse {
  transactions: Transaction[];
  total: number;
  skip: number;
  limit: number;
}

export const getAllTransactions = async (params?: {
  start_date?: string;
  end_date?: string;
  category_id?: string;
  transaction_type?: "income" | "expense" | "transfer";
  search?: string;
  limit?: number;
  skip?: number;
}): Promise<TransactionListResponse> => {
  const queryParams = new URLSearchParams();
  if (params?.start_date) queryParams.append("start_date", params.start_date);
  if (params?.end_date) queryParams.append("end_date", params.end_date);
  if (params?.category_id) queryParams.append("category_id", params.category_id);
  if (params?.transaction_type) queryParams.append("transaction_type", params.transaction_type);
  if (params?.search) queryParams.append("search", params.search);
  if (params?.limit) queryParams.append("limit", params.limit.toString());
  if (params?.skip) queryParams.append("skip", params.skip.toString());

  const url = `${API_BASE_URL}/transactions${
    queryParams.toString() ? `?${queryParams}` : ""
  }`;
  return apiRequest<TransactionListResponse>(url);
};

export const createTransaction = async (
  data: Partial<Omit<Transaction, "id">>
): Promise<Transaction> => {
  return apiRequest<Transaction>(`${API_BASE_URL}/transactions`, {
    method: "POST",
    body: JSON.stringify(data),
  });
};

export const updateTransaction = async (
  id: string,
  data: Partial<Transaction>
): Promise<Transaction> => {
  return apiRequest<Transaction>(`${API_BASE_URL}/transactions/${id}`, {
    method: "PUT",
    body: JSON.stringify(data),
  });
};

export const deleteTransaction = async (id: string): Promise<void> => {
  return apiRequest<void>(`${API_BASE_URL}/transactions/${id}`, {
    method: "DELETE",
  });
};
