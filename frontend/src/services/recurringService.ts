import { API_BASE_URL, apiRequest } from '@/utils/api';

export type RecurrenceType = 'daily' | 'weekly' | 'monthly' | 'yearly';

export interface RecurringTransaction {
  id: string;
  user_id: string;
  description: string;
  amount: number;
  transaction_type: 'income' | 'expense';
  category_id?: string;
  recurrence_type: RecurrenceType;
  start_date: string;
  end_date?: string;
  next_occurrence: string;
  is_active: boolean;
  created_at?: string;
  updated_at?: string;
}

export interface RecurringTransactionCreate {
  description: string;
  amount: number;
  transaction_type: 'income' | 'expense';
  category_id?: string;
  recurrence_type: RecurrenceType;
  start_date: string;
  end_date?: string;
}

export const getRecurringTransactions = async (): Promise<RecurringTransaction[]> => {
  return apiRequest<RecurringTransaction[]>(`${API_BASE_URL}/recurring`);
};

export const createRecurringTransaction = async (
  data: RecurringTransactionCreate
): Promise<RecurringTransaction> => {
  return apiRequest<RecurringTransaction>(`${API_BASE_URL}/recurring`, {
    method: 'POST',
    body: JSON.stringify(data),
  });
};

export const updateRecurringTransaction = async (
  id: string,
  data: Partial<RecurringTransactionCreate>
): Promise<RecurringTransaction> => {
  return apiRequest<RecurringTransaction>(`${API_BASE_URL}/recurring/${id}`, {
    method: 'PUT',
    body: JSON.stringify(data),
  });
};

export const deleteRecurringTransaction = async (id: string): Promise<void> => {
  return apiRequest<void>(`${API_BASE_URL}/recurring/${id}`, {
    method: 'DELETE',
  });
};

export interface UpcomingEvent {
  date: string;
  type: 'recurring' | 'goal';
  description: string;
  amount: number;
  entity_id: string;
  days_until: number;
}

export interface NextOccurrence {
  date: string;
  amount: number;
  description: string;
  recurring_id: string;
  is_past: boolean;
}

export interface CalendarEvent {
  date: string;
  events: Array<{
    type: 'recurring' | 'goal';
    id: string;
    description?: string;
    name?: string;
    amount: number;
    transaction_type?: string;
    recurrence_type?: string;
    target_amount?: number;
    current_amount?: number;
    progress_percent?: number;
  }>;
}

export const getUpcomingEvents = async (days: number = 30): Promise<UpcomingEvent[]> => {
  return apiRequest<UpcomingEvent[]>(`${API_BASE_URL}/recurring/upcoming-events?days=${days}`);
};

export const getNextOccurrences = async (recurringId: string, count: number = 12): Promise<NextOccurrence[]> => {
  return apiRequest<NextOccurrence[]>(`${API_BASE_URL}/recurring/${recurringId}/next-occurrences?count=${count}`);
};

export const getCalendarView = async (startDate: string, endDate: string): Promise<CalendarEvent[]> => {
  return apiRequest<CalendarEvent[]>(`${API_BASE_URL}/recurring/calendar?start_date=${startDate}&end_date=${endDate}`);
};
