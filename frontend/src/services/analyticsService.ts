import { BUDGET_API_URL, REPORTS_API_URL, apiRequest } from "@/utils/api";
import { Transaction } from "@/types";

export interface MonthlyData {
  month: string;
  income: number;
  expense: number;
}

export interface SavingsTrend {
  month: string;
  rate: number;
  amount: number;
}

export interface CategoryAnalysis {
  category: string;
  amount: number;
  percentage: number;
  color: string;
}

export interface FinancialHealthScore {
  score: number;
  factors: Array<{
    name: string;
    score: number;
    weight: number;
  }>;
}

export interface SmartInsight {
  id: string;
  type: "warning" | "success" | "info" | "tip";
  title: string;
  description: string;
  priority?: "high" | "medium" | "low";
}

export const getMonthlyIncomeExpense = async (
  months: number = 12
): Promise<MonthlyData[]> => {
  // Use centralized analytics from Report Service instead of re-aggregating on the client
  const data = await apiRequest<
    Array<{ month: string; income: number; expense: number }>
  >(`${REPORTS_API_URL}/analytics/monthly-trend?months=${months}`);

  return data
    .map((item) => ({
      month: item.month,
      income: item.income ?? 0,
      expense: item.expense ?? 0,
    }))
    .sort((a, b) => a.month.localeCompare(b.month));
};

export const getSavingsTrend = async (): Promise<SavingsTrend[]> => {
  const monthlyData = await getMonthlyIncomeExpense(12);

  return monthlyData.map((data) => {
    const amount = data.income - data.expense;
    const rate = data.income > 0 ? (amount / data.income) * 100 : 0;
    return {
      month: data.month,
      rate: Math.round(rate * 10) / 10,
      amount,
    };
  });
};

export const getCategoryAnalysis = async (period: string = "month"): Promise<CategoryAnalysis[]> => {
  return apiRequest<CategoryAnalysis[]>(
    `${REPORTS_API_URL}/category-analysis?period=${period}`
  );
};

export const getFinancialHealthScore =
  async (): Promise<FinancialHealthScore> => {
    const monthlyData = await getMonthlyIncomeExpense(3);
    const savingsTrend = await getSavingsTrend();

    const recentSavings = savingsTrend.slice(-3);
    const avgSavingsRate =
      recentSavings.reduce((sum, t) => sum + t.rate, 0) / recentSavings.length;

    const totalIncome = monthlyData.reduce((sum, m) => sum + m.income, 0);
    const totalExpense = monthlyData.reduce((sum, m) => sum + m.expense, 0);
    const spendingRatio =
      totalIncome > 0 ? (totalExpense / totalIncome) * 100 : 100;

    const savingsScore = Math.min(100, Math.max(0, avgSavingsRate * 2));
    const spendingScore = Math.min(100, Math.max(0, 100 - spendingRatio));

    const score = Math.round(savingsScore * 0.6 + spendingScore * 0.4);

    return {
      score,
      factors: [
        {
          name: "Tỷ lệ tiết kiệm",
          score: Math.round(savingsScore),
          weight: 60,
        },
        {
          name: "Kiểm soát chi tiêu",
          score: Math.round(spendingScore),
          weight: 40,
        },
      ],
    };
  };

export const generateSmartInsights = async (): Promise<SmartInsight[]> => {
  const insights = await apiRequest<SmartInsight[]>(
    `${REPORTS_API_URL}/insights`
  );
  return insights.map((insight) => ({
    ...insight,
    priority: insight.priority || "medium",
  }));
};
