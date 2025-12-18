import { Budget } from '@/types';
import { BUDGET_API_URL, apiRequest } from '@/utils/api';
import { safeParseNumber } from '@/utils/format';

/**
 * Normalizes a budget object to ensure all numeric fields are valid numbers
 * @param budget - The raw budget object from API
 * @returns Normalized budget with safe numeric values
 */
const normalizeBudget = (budget: Budget): Budget => {
  return {
    ...budget,
    amount: safeParseNumber(budget.amount, 0),
    spent: safeParseNumber(budget.spent, 0),
  };
};

export const getBudgets = async (params?: {
  month?: string;
  year?: number;
}): Promise<Budget[]> => {
  const queryParams = new URLSearchParams();
  if (params?.month) queryParams.append('month', params.month);
  if (params?.year) queryParams.append('year', params.year.toString());

  const url = `${BUDGET_API_URL}/budgets${queryParams.toString() ? `?${queryParams}` : ''}`;
  const budgets = await apiRequest<Budget[]>(url);

  // Normalize all budgets to ensure safe numeric values
  return budgets.map(normalizeBudget);
};

export const createBudget = async (data: Omit<Budget, 'id' | 'spent'>): Promise<Budget> => {
  const budget = await apiRequest<Budget>(`${BUDGET_API_URL}/budgets`, {
    method: 'POST',
    body: JSON.stringify(data),
  });
  return normalizeBudget(budget);
};

export const updateBudget = async (id: string, data: Partial<Budget>): Promise<Budget> => {
  const budget = await apiRequest<Budget>(`${BUDGET_API_URL}/budgets/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(data),
  });
  return normalizeBudget(budget);
};

export const deleteBudget = async (id: string): Promise<void> => {
  return apiRequest<void>(`${BUDGET_API_URL}/budgets/${id}`, {
    method: 'DELETE',
  });
};

export const getTotalBudget = async () => {
  const budgets = await getBudgets();
  const total = budgets.reduce((sum, b) => sum + safeParseNumber(b.amount, 0), 0);
  const spent = budgets.reduce((sum, b) => sum + safeParseNumber(b.spent, 0), 0);
  return { total, spent };
};
