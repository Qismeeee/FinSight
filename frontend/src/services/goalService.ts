import { API_BASE_URL, apiRequest } from '@/utils/api';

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
  priority?: 'high' | 'medium' | 'low';
  icon?: string;
  color?: string;
  created_at?: string;
  updated_at?: string;
}

export interface GoalMilestone {
  id: string;
  goal_id: string;
  milestone_date: string;
  target_amount: number;
  description?: string;
  achieved: boolean;
  achieved_at?: string;
}

export const getGoals = async (): Promise<Goal[]> => {
  return apiRequest<Goal[]>(`${API_BASE_URL}/goals`);
};

export const createGoal = async (
  goalData: Omit<Goal, "id" | "user_id" | "created_at" | "updated_at">
): Promise<Goal> => {
  return apiRequest<Goal>(`${API_BASE_URL}/goals`, {
    method: "POST",
    body: JSON.stringify(goalData),
  });
};

export const updateGoal = async (
  id: string,
  updates: Partial<Goal>
): Promise<Goal> => {
  return apiRequest<Goal>(`${API_BASE_URL}/goals/${id}`, {
    method: "PUT",
    body: JSON.stringify(updates),
  });
};

export const deleteGoal = async (id: string): Promise<void> => {
  return apiRequest<void>(`${API_BASE_URL}/goals/${id}`, {
    method: "DELETE",
  });
};

export const getGoalMilestones = async (goalId: string): Promise<GoalMilestone[]> => {
  return apiRequest<GoalMilestone[]>(`${API_BASE_URL}/goals/${goalId}/milestones`);
};

export const getTetPlan = async () => {
  const goals = await getGoals();
  const tetGoal = goals.find((g) => g.category === "tet");

  if (!tetGoal) {
    return null;
  }

  // Calculate monthly needed if not set in goal
  let monthlyNeeded = tetGoal.monthly_target || 0;
  
  if (!monthlyNeeded && tetGoal.target_date) {
    const now = new Date();
    const targetDate = new Date(tetGoal.target_date);
    const monthsRemaining = Math.max(
      1,
      Math.ceil(
        (targetDate.getTime() - now.getTime()) / (1000 * 60 * 60 * 24 * 30)
      )
    );
    const remaining = Math.max(0, tetGoal.target_amount - tetGoal.current_amount);
    monthlyNeeded = remaining > 0 && monthsRemaining > 0 ? remaining / monthsRemaining : 0;
  }

  // Generate breakdown from goal data (can be enhanced with actual transaction data)
  const breakdown = [
    { name: "Tiền mừng tuổi", amount: tetGoal.target_amount * 0.3 },
    { name: "Quà tặng", amount: tetGoal.target_amount * 0.25 },
    { name: "Thực phẩm", amount: tetGoal.target_amount * 0.2 },
    { name: "Trang trí", amount: tetGoal.target_amount * 0.15 },
    { name: "Khác", amount: tetGoal.target_amount * 0.1 },
  ];

  return {
    totalEstimate: tetGoal.target_amount,
    saved: tetGoal.current_amount,
    monthlyNeeded: Math.ceil(monthlyNeeded),
    breakdown,
  };
};
