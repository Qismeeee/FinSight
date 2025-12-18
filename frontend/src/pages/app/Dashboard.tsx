import * as React from "react";
import { PageContainer } from "@/components/layout/PageContainer";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  StatCard,
} from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import {
  Skeleton,
  DashboardCardSkeleton,
  TransactionSkeleton,
} from "@/components/ui/skeleton";
import { useTranslation } from "@/i18n";

// Type definitions
interface DashboardStats {
  monthlyIncome: number;
  monthlyExpense: number;
  savingsRate: number;
  tetFundProgress: number;
  incomeChange?: number;
  expenseChange?: number;
  savingsChange?: number;
  tetFundChange?: number;
}

interface Transaction {
  id: string;
  description: string;
  amount: number;
  transaction_date: string;
  transaction_type: "income" | "expense" | "transfer";
  category_id: string;
  notes?: string;
}

interface CategorySpending {
  category: string;
  amount: number;
  percentage: number;
}

interface Insight {
  id: string;
  type: "success" | "warning" | "info";
  title: string;
  description: string;
}
import {
  getDashboardStats,
  getRecentTransactions,
  getCategorySpending,
  getInsights,
} from "@/services/dashboardService";
import { formatCurrency, formatDate } from "@/utils/format";
import { EXPENSE_CATEGORIES } from "@/utils/constants";
import {
  Plus,
  TrendingUp,
  AlertCircle,
  CheckCircle,
  CreditCard,
  PiggyBank,
  Gift,
  MessageSquare,
  BarChart3,
  Loader2,
} from "lucide-react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { UpcomingEventsWidget } from "@/components/dashboard/UpcomingEventsWidget";

const getInsightIconBackgroundClass = (type: "success" | "warning" | "info") => {
  if (type === "success") return "bg-emerald-500/15 dark:bg-emerald-500/20 border border-emerald-500/20";
  if (type === "warning") return "bg-amber-500/15 dark:bg-amber-500/20 border border-amber-500/20";
  return "bg-blue-500/15 dark:bg-blue-500/20 border border-blue-500/20";
};

const InsightIcon: React.FC<{ type: "success" | "warning" | "info"; className?: string }> = ({
  type,
  className = "w-6 h-6",
}) => {
  if (type === "success") {
    return <CheckCircle className={`${className} text-emerald-600 dark:text-emerald-400`} />;
  }
  if (type === "warning") {
    return <AlertCircle className={`${className} text-amber-600 dark:text-amber-400`} />;
  }
  return <TrendingUp className={`${className} text-blue-600 dark:text-blue-400`} />;
};

export default function Dashboard() {
  const { t } = useTranslation();
  
  const {
    data: stats,
    isLoading: statsLoading,
    error: statsError,
  } = useQuery({
    queryKey: ["dashboardStats"],
    queryFn: getDashboardStats,
  });

  const {
    data: transactions,
    isLoading: transactionsLoading,
    error: transactionsError,
  } = useQuery({
    queryKey: ["recentTransactions"],
    queryFn: () => getRecentTransactions(5),
  });

  const {
    data: categorySpending,
    isLoading: categoryLoading,
    error: categoryError,
  } = useQuery({
    queryKey: ["categorySpending"],
    queryFn: getCategorySpending,
  });

  const {
    data: insights,
    isLoading: insightsLoading,
    error: insightsError,
  } = useQuery({
    queryKey: ["insights"],
    queryFn: getInsights,
    retry: 1,
    staleTime: 30000,
  });

  // Show error toast when queries fail
  React.useEffect(() => {
    if (statsError) {
      toast.error(`${t("dashboard.errors.stats")}: ${statsError.message}`);
    }
    if (transactionsError) {
      toast.error(`${t("dashboard.errors.transactions")}: ${transactionsError.message}`);
    }
    if (categoryError) {
      toast.error(`${t("dashboard.errors.category")}: ${categoryError.message}`);
    }
    if (insightsError) {
      toast.error(`${t("dashboard.errors.insights")}: ${insightsError.message}`);
    }
  }, [statsError, transactionsError, categoryError, insightsError, t]);

  const isLoading =
    statsLoading || transactionsLoading || categoryLoading || insightsLoading;

  const getCategoryIcon = (categoryId: string) => {
    return EXPENSE_CATEGORIES.find((c) => c.id === categoryId)?.icon || "💰";
  };

  if (isLoading) {
    return (
      <PageContainer>
        <div className="flex items-center justify-center h-64">
          <Loader2 className="h-8 w-8 animate-spin text-primary" />
        </div>
      </PageContainer>
    );
  }

  return (
    <PageContainer>
      {/* Page Header */}
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-foreground mb-2">
          {t("dashboard.title")}
        </h1>
        <p className="text-muted-foreground">
          {t("dashboard.welcome")}
        </p>
      </div>

      {/* Quick Stats */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
        {statsLoading ? (
          <>
            <DashboardCardSkeleton />
            <DashboardCardSkeleton />
            <DashboardCardSkeleton />
            <DashboardCardSkeleton />
          </>
        ) : (
          <>
            <StatCard
              title={t("dashboard.income")}
              value={formatCurrency(stats?.monthlyIncome || 0)}
              change={{
                value: `${(stats?.incomeChange ?? 0) >= 0 ? '+' : ''}${(stats?.incomeChange ?? 0).toFixed(1)}% ${t("dashboard.vsLastMonth")}`,
                type: (stats?.incomeChange ?? 0) >= 0 ? "increase" : "decrease"
              }}
              icon={<TrendingUp className="h-5 w-5" />}
              loading={statsLoading}
            />
            <StatCard
              title={t("dashboard.expense")}
              value={formatCurrency(stats?.monthlyExpense || 0)}
              change={{
                value: `${(stats?.expenseChange ?? 0) >= 0 ? '+' : ''}${(stats?.expenseChange ?? 0).toFixed(1)}% ${t("dashboard.vsLastMonth")}`,
                type: (stats?.expenseChange ?? 0) <= 0 ? "increase" : "decrease"
              }}
              icon={<CreditCard className="h-5 w-5" />}
              loading={statsLoading}
            />
            <StatCard
              title={t("dashboard.savings")}
              value={`${stats?.savingsRate || 0}%`}
              change={{
                value: `${(stats?.savingsChange ?? 0) >= 0 ? '+' : ''}${(stats?.savingsChange ?? 0).toFixed(1)}% ${t("dashboard.vsLastMonth")}`,
                type: (stats?.savingsChange ?? 0) >= 0 ? "increase" : "decrease"
              }}
              icon={<PiggyBank className="h-5 w-5" />}
              loading={statsLoading}
            />
            <StatCard
              title={t("dashboard.tetFund")}
              value={`${stats?.tetFundProgress || 0}%`}
              change={{
                value: `${(stats?.tetFundChange ?? 0) >= 0 ? '+' : ''}${(stats?.tetFundChange ?? 0).toFixed(1)}% ${t("dashboard.vsLastMonth")}`,
                type: (stats?.tetFundChange ?? 0) >= 0 ? "increase" : "decrease"
              }}
              icon={<Gift className="h-5 w-5" />}
              loading={statsLoading}
            />
          </>
        )}
      </div>

      {/* Insights */}
      <Card className="mb-8">
        <CardHeader>
          <CardTitle>
            {t("dashboard.insights")}
          </CardTitle>
        </CardHeader>
        <CardContent className="p-6">
          <div className={`grid gap-5 ${
            insights && insights.length === 1 
              ? 'grid-cols-1' 
              : insights && insights.length === 2
              ? 'grid-cols-1 md:grid-cols-2'
              : 'grid-cols-1 md:grid-cols-2 lg:grid-cols-3'
          }`}>
          {insightsLoading ? (
            <>
              <DashboardCardSkeleton />
              <DashboardCardSkeleton />
              <DashboardCardSkeleton />
            </>
            ) : insights && insights.length > 0 ? (
              insights.map((insight: Insight) => (
              <Card
                key={insight.id}
                variant="interactive"
                  className={`p-6 hover:shadow-xl transition-all duration-300 border-2 hover:border-primary/20 bg-gradient-to-br from-background to-muted/30 ${
                    insights.length <= 2 ? 'min-h-[140px]' : ''
                  }`}
              >
                  <div className="flex items-start gap-5 h-full">
                   <div
                       className={`flex-shrink-0 w-14 h-14 rounded-xl flex items-center justify-center shadow-lg ${getInsightIconBackgroundClass(insight.type)}`}
                   >
                      <InsightIcon type={insight.type} className="w-7 h-7" />
                   </div>
                    <div className="flex-1 min-w-0 space-y-3 flex flex-col justify-center">
                      <h3 className="text-lg font-bold text-foreground leading-tight">
                      {insight.title}
                    </h3>
                      <p className="text-base text-muted-foreground leading-relaxed">
                      {insight.description}
                    </p>
                  </div>
                </div>
              </Card>
              ))
            ) : (
              <div className="md:col-span-3 py-8">
                <div className="text-center text-muted-foreground">
                  <p>
                    {t("dashboard.noInsights")}
                  </p>
                </div>
              </div>
          )}
        </div>
        </CardContent>
      </Card>

      {/* Upcoming Events Widget */}
      <div className="mb-6">
        <UpcomingEventsWidget />
      </div>

      <div className="grid lg:grid-cols-2 gap-6">
        {/* Category Spending */}
        <div>
          <Card variant="elevated" className="h-full">
            <CardHeader>
              <div className="flex items-center justify-between">
                <CardTitle>
                  {t("dashboard.categorySpending")}
                </CardTitle>
                <Link to="/app/budget">
                  <Button variant="ghost" size="sm" className="text-sm">
                    {t("common.viewAll")}
                  </Button>
                </Link>
              </div>
            </CardHeader>
            <CardContent>
              {categoryLoading ? (
                <div className="space-y-4">
                  {Array.from({ length: 5 }).map((_, i) => (
                    <div key={`skeleton-${i}`} className="space-y-2">
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-3">
                          <Skeleton variant="circle" size="avatar" />
                          <Skeleton size="default" className="w-24" />
                        </div>
                        <Skeleton size="default" className="w-16" />
                      </div>
                      <Skeleton size="sm" className="w-full h-1.5" />
                    </div>
                  ))}
                </div>
              ) : (
                <div className="space-y-4">
                  {categorySpending?.map((item: CategorySpending) => (
                    <div key={item.category}>
                      <div className="flex items-center justify-between mb-2">
                        <div className="flex items-center gap-3 text-sm">
                          <div className="w-8 h-8 rounded-full bg-primary/10 flex items-center justify-center flex-shrink-0">
                            <span className="text-base">
                              {getCategoryIcon(item.category.toLowerCase())}
                            </span>
                          </div>
                          <span className="font-medium text-foreground">
                            {item.category}
                          </span>
                        </div>
                        <div className="text-sm font-semibold text-foreground financial-text">
                          {formatCurrency(item.amount)}
                        </div>
                      </div>
                      <div className="flex items-center gap-2">
                        <div className="flex-1 bg-primary/10 rounded-full h-1.5">
                          <div
                            className="bg-primary rounded-full h-1.5 transition-all duration-300"
                            style={{ width: `${item.percentage}%` }}
                          />
                        </div>
                        <span className="text-xs text-muted-foreground font-medium w-10 text-right">
                          {item.percentage}%
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </div>

        {/* Recent Transactions */}
        <div>
          <Card variant="elevated" className="h-full">
            <CardHeader>
              <div className="flex items-center justify-between">
                <CardTitle>
                  {t("dashboard.recentTransactions")}
                </CardTitle>
                <Link to="/app/transactions">
                  <Button variant="ghost" size="sm" className="text-sm">
                    {t("common.viewAll")}
                  </Button>
                </Link>
              </div>
            </CardHeader>
            <CardContent>
              {transactionsLoading ? (
                <div className="space-y-2">
                  {Array.from({ length: 5 }).map((_, i) => (
                    <TransactionSkeleton key={`tx-skeleton-${i}`} />
                  ))}
                </div>
              ) : (
                <div className="space-y-2">
                  {transactions?.map((transaction: Transaction) => (
                    <div
                      key={transaction.id}
                      className="flex items-center justify-between py-3 px-2 rounded-lg hover:bg-accent/50 transition-colors cursor-pointer group"
                    >
                      <div className="flex items-center gap-3 flex-1 min-w-0">
                        <div className="w-10 h-10 rounded-full bg-primary/10 flex items-center justify-center flex-shrink-0 group-hover:bg-primary/20 transition-colors">
                          <span className="text-lg">
                            {getCategoryIcon(transaction.category_id)}
                          </span>
                        </div>
                        <div className="flex-1 min-w-0">
                          <p className="text-sm font-medium text-foreground truncate">
                            {transaction.description}
                          </p>
                          <p className="text-xs text-muted-foreground">
                            {formatDate(transaction.transaction_date)}
                          </p>
                        </div>
                      </div>
                      <div
                        className={`text-sm font-semibold whitespace-nowrap ml-3 financial-text ${
                          transaction.transaction_type === "income" ? "text-success" : "text-destructive"
                        }`}
                      >
                        {transaction.transaction_type === "income" ? "+" : "-"}
                        {formatCurrency(transaction.amount)}
                      </div>
                    </div>
                  )) || (
                    <div className="text-center text-muted-foreground py-8">
                      <p>{t("dashboard.noTransactions")}</p>
                    </div>
                  )}
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      </div>

      {/* Quick Actions */}
      <div className="mt-8">
        <h2 className="text-base font-semibold text-gray-900 dark:text-white mb-4">
          {t("dashboard.quickActions")}
        </h2>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
          <Link to="/app/transactions">
            <Card className="p-5 hover:shadow-md hover:border-primary/20 transition-all cursor-pointer group">
              <div className="w-10 h-10 rounded-lg bg-primary/10 dark:bg-primary/20 flex items-center justify-center mb-3 group-hover:scale-110 transition-transform">
                <Plus className="w-5 h-5 text-primary" />
              </div>
              <p className="text-sm font-medium text-gray-900 dark:text-white">
                {t("dashboard.addTransaction")}
              </p>
            </Card>
          </Link>
          <Link to="/app/budget">
            <Card className="p-5 hover:shadow-md hover:border-primary/20 transition-all cursor-pointer group">
              <div className="w-10 h-10 rounded-lg bg-primary/10 dark:bg-primary/20 flex items-center justify-center mb-3 group-hover:scale-110 transition-transform">
                <BarChart3 className="w-5 h-5 text-primary" />
              </div>
              <p className="text-sm font-medium text-gray-900 dark:text-white">
                {t("dashboard.setBudget")}
              </p>
            </Card>
          </Link>
          <Link to="/app/goals">
            <Card className="p-5 hover:shadow-md hover:border-primary/20 transition-all cursor-pointer group">
              <div className="w-10 h-10 rounded-lg bg-primary/10 dark:bg-primary/20 flex items-center justify-center mb-3 group-hover:scale-110 transition-transform">
                <Gift className="w-5 h-5 text-primary" />
              </div>
              <p className="text-sm font-medium text-gray-900 dark:text-white">
                {t("dashboard.tetPlan")}
              </p>
            </Card>
          </Link>
          <Link to="/app/assistant">
            <Card className="p-5 hover:shadow-md hover:border-primary/20 transition-all cursor-pointer group">
              <div className="w-10 h-10 rounded-lg bg-primary/10 dark:bg-primary/20 flex items-center justify-center mb-3 group-hover:scale-110 transition-transform">
                <MessageSquare className="w-5 h-5 text-primary" />
              </div>
              <p className="text-sm font-medium text-gray-900 dark:text-white">
                {t("dashboard.aiAssistant")}
              </p>
            </Card>
          </Link>
        </div>
      </div>
    </PageContainer>
  );
}
