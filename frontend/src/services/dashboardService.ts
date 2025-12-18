import { Transaction, Insight } from '@/types';
import { API_BASE_URL, REPORTS_API_URL, apiRequest } from '@/utils/api';

interface DashboardStats {
  monthlyIncome: number;
  monthlyExpense: number;
  savingsRate: number;
  tetFundProgress?: number;
  incomeChange?: number;
  expenseChange?: number;
  savingsChange?: number;
  tetFundChange?: number;
}

export const getDashboardStats = async (): Promise<DashboardStats> => {
  return apiRequest<DashboardStats>(`${API_BASE_URL}/transactions/stats`);
};

export const getRecentTransactions = async (limit: number = 5): Promise<Transaction[]> => {
  const response = await apiRequest<{ transactions: Transaction[]; total: number; skip: number; limit: number }>(`${API_BASE_URL}/transactions?limit=${limit}`);
  return response.transactions;
};

export const getCategorySpending = async () => {
  return apiRequest<Array<{
    category: string;
    amount: number;
    percentage: number;
    color: string;
  }>>(`${REPORTS_API_URL}/category-analysis?period=month`);
};

export const getInsights = async (): Promise<Insight[]> => {
  return apiRequest<Insight[]>(`${REPORTS_API_URL}/insights`);
};
