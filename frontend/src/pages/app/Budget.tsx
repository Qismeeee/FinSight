import { useState } from "react";
import { PageContainer } from "@/components/layout/PageContainer";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
  DialogDescription,
} from "@/components/ui/dialog";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  getBudgets,
  getTotalBudget,
  createBudget,
  updateBudget,
  deleteBudget,
} from "@/services/budgetService";
import { getCategories } from "@/services/categoryService";
import { formatCurrency, safeParseNumber } from "@/utils/format";
import {
  Plus,
  MoreHorizontal,
  Edit,
  Trash,
  AlertTriangle,
  Tag,
  Loader2,
} from "lucide-react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { useEffect } from "react";
import type { Budget } from "@/types";
import { useTranslation } from "@/i18n";
import { useLocale } from "@/hooks/useLocale";

const getCurrentMonth = () => {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
};

type PeriodType = "weekly" | "monthly" | "yearly";

interface FormData {
  category_id: string;
  amount: string;
  month: string;
  period_type: PeriodType;
}

const defaultFormData: FormData = {
  category_id: "",
  amount: "",
  month: getCurrentMonth(),
  period_type: "monthly",
};

export default function BudgetPage() {
  const { t } = useTranslation();
  const locale = useLocale();
  const queryClient = useQueryClient();
  const [isCreateOpen, setIsCreateOpen] = useState(false);
  const [editBudget, setEditBudget] = useState<Budget | null>(null);
  const [deleteDialogOpen, setDeleteDialogOpen] = useState(false);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [formData, setFormData] = useState<FormData>(defaultFormData);

  const getMonthOptions = () => {
    const options = [];
    const now = new Date();
    for (let i = -2; i <= 3; i++) {
      const date = new Date(now.getFullYear(), now.getMonth() + i, 1);
      const value = `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}`;
      const label = date.toLocaleDateString(locale, {
        month: "long",
        year: "numeric",
      });
      options.push({ value, label });
    }
    return options;
  };

  const {
    data: budgets,
    isLoading: budgetsLoading,
    error: budgetsError,
  } = useQuery<Budget[]>({
    queryKey: ["budgets"],
    queryFn: async () => getBudgets(),
  });

  const {
    data: categories,
    isLoading: categoriesLoading,
    error: categoriesError,
  } = useQuery({
    queryKey: ["categories"],
    queryFn: async () => getCategories({ include_system: true }),
  });

  const {
    data: totalData,
    isLoading: totalLoading,
    error: totalError,
  } = useQuery<{ total: number; spent: number }>({
    queryKey: ["totalBudget"],
    queryFn: async () => getTotalBudget(),
  });

  useEffect(() => {
    if (budgetsError) {
      toast.error(
        t('budget.toasts.loadBudgetsError') + ": " + (budgetsError as Error).message
      );
    }
    if (totalError) {
      toast.error(
        t('budget.toasts.loadTotalError') + ": " + (totalError as Error).message
      );
    }
    if (categoriesError) {
      toast.error(
        t('budget.toasts.loadBudgetsError') + ": " + (categoriesError as Error).message
      );
    }
  }, [budgetsError, totalError, categoriesError, t]);

  const [overlapDialogOpen, setOverlapDialogOpen] = useState(false);
  const [overlappingBudget, setOverlappingBudget] = useState<Budget | null>(null);

  const createMutation = useMutation({
    mutationFn: createBudget,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["budgets"] });
      queryClient.invalidateQueries({ queryKey: ["totalBudget"] });
      toast.success(t('budget.toasts.createSuccess'));
      handleCloseDialog();
    },
    onError: async (error: any) => {
      // Check if error is budget overlap
      const errorDetail = error?.response?.data?.detail;
      if (errorDetail?.error === "budget_overlap" && errorDetail?.existing_budget) {
        // Show dialog with existing budget info and option to update
        setOverlappingBudget({
          id: errorDetail.existing_budget.id,
          category_id: errorDetail.existing_budget.category_id,
          category_name: errorDetail.existing_budget.category_name,
          name: errorDetail.existing_budget.name,
          amount: errorDetail.existing_budget.amount,
          spent: 0,
          period_type: errorDetail.existing_budget.period_type,
          start_date: errorDetail.existing_budget.start_date,
          end_date: errorDetail.existing_budget.end_date,
        } as Budget);
        setOverlapDialogOpen(true);
      } else {
        toast.error(t('budget.toasts.createError') + ": " + (errorDetail?.message || error.message));
      }
    },
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, data }: { id: string; data: Partial<Budget> }) =>
      updateBudget(id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["budgets"] });
      queryClient.invalidateQueries({ queryKey: ["totalBudget"] });
      toast.success(t('budget.toasts.updateSuccess'));
      handleCloseDialog();
    },
    onError: (error: Error) =>
      toast.error(t('budget.toasts.updateError') + ": " + error.message),
  });

  const deleteMutation = useMutation({
    mutationFn: deleteBudget,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["budgets"] });
      queryClient.invalidateQueries({ queryKey: ["totalBudget"] });
      toast.success(t('budget.toasts.deleteSuccess'));
      setDeleteDialogOpen(false);
      setDeletingId(null);
    },
    onError: (error: Error) =>
      toast.error(t('budget.toasts.deleteError') + ": " + error.message),
  });

  const isLoading = budgetsLoading || totalLoading || categoriesLoading;
  const total = safeParseNumber(totalData?.total, 0);
  const spent = safeParseNumber(totalData?.spent, 0);
  const percentage = total > 0 ? Math.round((spent / total) * 100) : 0;

  const getCategoryName = (categoryId: string) => {
    const match = categories?.find((c: any) => c.id === categoryId);
    return match?.name || categoryId;
  };

  const getCategoryIcon = (categoryId: string) => {
    const match = categories?.find((c: any) => c.id === categoryId);
    const icon = match?.icon;
    // If backend stores an emoji, use it; otherwise render a clean fallback in UI.
    if (typeof icon === "string") {
      const trimmed = icon.trim();
      // Heuristic: emojis are typically short and non-alphanumeric.
      const looksLikeEmoji =
        trimmed.length > 0 &&
        trimmed.length <= 4 &&
        !/^[a-z0-9_\-]+$/i.test(trimmed);
      if (looksLikeEmoji) return trimmed;
    }
    return "";
  };

  const getProgressColor = (percentage: number, threshold?: number | null) => {
    const safeThreshold = typeof threshold === "number" ? threshold * 100 : 80;
    if (percentage >= 100) return "text-destructive";
    if (percentage >= safeThreshold) return "text-warning";
    return "text-success";
  };

  const handleCloseDialog = () => {
    setIsCreateOpen(false);
    setEditBudget(null);
    setFormData(defaultFormData);
  };

  const handleEdit = (budget: Budget) => {
    setEditBudget(budget);
    const startDate = budget.start_date ? budget.start_date.substring(0, 7) : getCurrentMonth();
    setFormData({
      category_id: budget.category_id,
      amount: safeParseNumber(budget.amount, 0).toString(),
      month: startDate,
      period_type: budget.period_type ?? "monthly",
    });
    setIsCreateOpen(true);
  };

  const handleDeleteClick = (id: string) => {
    setDeletingId(id);
    setDeleteDialogOpen(true);
  };

  const handleConfirmDelete = () => {
    if (deletingId) {
      deleteMutation.mutate(deletingId);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!formData.amount || !formData.category_id) {
      toast.error(t('budget.toasts.validationError'));
      return;
    }

    const [year, month] = formData.month.split("-").map(Number);
    const startDate = new Date(year, month - 1, 1);
    const endDate = new Date(year, month, 0);

    const budgetData = {
      category_id: formData.category_id,
      category_name: getCategoryName(formData.category_id),
      amount: Number.parseFloat(formData.amount),
      period_type: formData.period_type,
      start_date: startDate.toISOString().split("T")[0],
      end_date: endDate.toISOString().split("T")[0],
    };

    if (editBudget) {
      updateMutation.mutate({ id: editBudget.id, data: budgetData });
    } else {
      createMutation.mutate(budgetData);
    }
  };

  const isPending =
    createMutation.isPending ||
    updateMutation.isPending ||
    deleteMutation.isPending;

  if (isLoading) {
    return (
      <PageContainer
        title={t('budget.title')}
        description={t('budget.description')}
      >
        <div className="flex items-center justify-center h-64">
          <Loader2 className="h-8 w-8 animate-spin text-primary" />
        </div>
      </PageContainer>
    );
  }

  return (
    <PageContainer
      title={t('budget.title')}
      description={t('budget.description')}
      action={
        <Dialog open={isCreateOpen} onOpenChange={setIsCreateOpen}>
          <DialogTrigger asChild>
            <Button className="bg-gradient-primary">
              <Plus className="w-4 h-4 mr-2" />
              {t('budget.form.create')}
            </Button>
          </DialogTrigger>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>
                {editBudget ? t('budget.editBudget') : t('budget.form.createNew')}
              </DialogTitle>
              <DialogDescription>
                {editBudget
                  ? t('budget.form.editDescription')
                  : t('budget.form.createDescription')}
              </DialogDescription>
            </DialogHeader>
            <form onSubmit={handleSubmit} className="space-y-4">
              <div className="space-y-2">
                <Label>{t('budget.form.categoryLabel')}</Label>
                <Select
                  value={formData.category_id}
                  onValueChange={(value) =>
                    setFormData({ ...formData, category_id: value })
                  }
                >
                  <SelectTrigger>
                    <SelectValue placeholder={t('budget.form.categoryPlaceholder')} />
                  </SelectTrigger>
                  <SelectContent>
                    {(categories || []).map((cat: any) => (
                      <SelectItem key={cat.id} value={cat.id}>
                        <span className="inline-flex items-center gap-2">
                          {(() => {
                            const icon = typeof cat.icon === "string" ? cat.icon.trim() : "";
                            const looksLikeEmoji =
                              icon.length > 0 &&
                              icon.length <= 4 &&
                              !/^[a-z0-9_\-]+$/i.test(icon);
                            if (looksLikeEmoji) return <span>{icon}</span>;
                            return <Tag className="h-4 w-4 text-muted-foreground" />;
                          })()}
                          <span>{cat.name}</span>
                        </span>
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              <div className="space-y-2">
                <Label>{t('budget.form.amountLabel')}</Label>
                <Input
                  type="number"
                  placeholder="5000000"
                  value={formData.amount}
                  onChange={(e) =>
                    setFormData({ ...formData, amount: e.target.value })
                  }
                  required
                />
              </div>

              <div className="space-y-2">
                <Label>{t('budget.form.monthLabel')}</Label>
                <Select
                  value={formData.month}
                  onValueChange={(value) =>
                    setFormData({ ...formData, month: value })
                  }
                >
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {getMonthOptions().map((option) => (
                      <SelectItem key={option.value} value={option.value}>
                        {option.label}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              <div className="flex gap-2">
                <Button
                  type="button"
                  variant="outline"
                  className="flex-1"
                  onClick={handleCloseDialog}
                >
                  {t('common.cancel')}
                </Button>
                <Button
                  type="submit"
                  className="flex-1 bg-gradient-primary"
                  disabled={isPending}
                >
                  {isPending ? (
                    <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                  ) : null}
                  {editBudget ? t('budget.form.update') : t('budget.form.create')}
                </Button>
              </div>
            </form>
          </DialogContent>
        </Dialog>
      }
    >
      {/* Total Budget */}
      <Card className="p-6 mb-6">
        <div className="flex items-center justify-between mb-4">
          <div>
            <p className="text-sm text-muted-foreground">
              {t('budget.summary.totalThisMonth')}
            </p>
            <p className="text-3xl font-bold mt-1">{formatCurrency(total, locale)}</p>
          </div>
          <div className="text-right">
            <p className="text-sm text-muted-foreground">{t('budget.summary.spent')}</p>
            <p className="text-2xl font-semibold mt-1 text-destructive">
              {formatCurrency(spent, locale)}
            </p>
          </div>
        </div>
        <div className="space-y-2">
          <div className="flex items-center justify-between text-sm">
            <span className="text-muted-foreground">{t('budget.summary.usageProgress')}</span>
            <span className={`font-semibold ${getProgressColor(percentage)}`}>
              {percentage}%
            </span>
          </div>
          <Progress value={percentage} className="h-3" />
        </div>
      </Card>

      {/* Category Budgets */}
      <div className="space-y-4">
        <h2 className="text-lg font-semibold">{t('budget.summary.byCategory')}</h2>

        {budgets?.length === 0 && (
          <Card className="p-8 text-center">
            <p className="text-muted-foreground mb-4">
              {t('budget.emptyState')}
            </p>
            <Button
              onClick={() => setIsCreateOpen(true)}
              className="bg-gradient-primary"
            >
              <Plus className="w-4 h-4 mr-2" />
              {t('budget.form.create')}
            </Button>
          </Card>
        )}

        {budgets?.map((budget) => {
          const budgetAmount = safeParseNumber(budget.amount, 0);
          const budgetSpent = safeParseNumber(budget.spent, 0);
          const categoryPercentage =
            budgetAmount > 0
              ? Math.round((budgetSpent / budgetAmount) * 100)
              : 0;
          const thresholdRatio =
            typeof budget.alert_threshold === "number"
              ? budget.alert_threshold
              : 0.8;
          const isOverBudget = categoryPercentage >= 100;
          const isWarning =
            categoryPercentage >= thresholdRatio * 100 &&
            categoryPercentage < 100;

          return (
            <Card key={budget.id} className="p-5">
              <div className="flex items-start justify-between mb-3">
                <div className="flex items-center gap-3">
                  <span className="text-3xl">
                    {getCategoryIcon(budget.category_id) || "💰"}
                  </span>
                  <div>
                    <h3 className="font-semibold">
                      {budget.category_name || getCategoryName(budget.category_id)}
                    </h3>
                    <p className="text-sm text-muted-foreground">
                      {formatCurrency(budgetSpent, locale)} /{" "}
                      {formatCurrency(budgetAmount, locale)}
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  {(isOverBudget || isWarning) && (
                    <Badge variant={isOverBudget ? "destructive" : "outline"}>
                      {isOverBudget ? (
                        <>
                          <AlertTriangle className="w-3 h-3 mr-1" />
                          {t('budget.status.overBudget')}
                        </>
                      ) : (
                        <>
                          <AlertTriangle className="w-3 h-3 mr-1" />
                          {t('budget.status.nearLimit')}
                        </>
                      )}
                    </Badge>
                  )}
                  <DropdownMenu>
                    <DropdownMenuTrigger asChild>
                      <Button variant="ghost" size="icon" className="h-8 w-8">
                        <MoreHorizontal className="h-4 w-4" />
                      </Button>
                    </DropdownMenuTrigger>
                    <DropdownMenuContent align="end">
                      <DropdownMenuItem onClick={() => handleEdit(budget)}>
                        <Edit className="h-4 w-4 mr-2" />
                        {t('common.edit')}
                      </DropdownMenuItem>
                      <DropdownMenuItem
                        onClick={() => handleDeleteClick(budget.id)}
                        className="text-destructive focus:text-destructive"
                      >
                        <Trash className="h-4 w-4 mr-2" />
                        {t('common.delete')}
                      </DropdownMenuItem>
                    </DropdownMenuContent>
                  </DropdownMenu>
                </div>
              </div>

              <div className="space-y-2">
                <Progress
                  value={Math.min(categoryPercentage, 100)}
                  className="h-2"
                />
                <div className="flex items-center justify-between text-xs">
                  <span className="text-muted-foreground">
                    {t('budget.summary.remaining')}:{" "}
                    {formatCurrency(Math.max(0, budgetAmount - budgetSpent), locale)}
                  </span>
                  <span
                    className={`font-semibold ${getProgressColor(
                      categoryPercentage,
                      budget.alert_threshold
                    )}`}
                  >
                    {categoryPercentage}%
                  </span>
                </div>
              </div>
            </Card>
          );
        })}
      </div>

      {/* Warning Summary */}
      {budgets?.some((b) => {
        const amount = safeParseNumber(b.amount, 0);
        const spent = safeParseNumber(b.spent, 0);
        const ratio = amount > 0 ? spent / amount : 0;
        const threshold =
          typeof b.alert_threshold === "number" ? b.alert_threshold : 0.8;
        return ratio >= threshold;
      }) && (
        <Card className="p-5 mt-6 bg-warning/10 border-warning">
          <div className="flex gap-3">
            <AlertTriangle className="w-5 h-5 text-warning flex-shrink-0 mt-0.5" />
            <div>
              <h3 className="font-semibold mb-1">{t('budget.warningTitle')}</h3>
              <p className="text-sm text-muted-foreground">
                {t('budget.warningDescription')}
              </p>
            </div>
          </div>
        </Card>
      )}

      {/* Delete Confirmation Dialog */}
      <AlertDialog open={deleteDialogOpen} onOpenChange={setDeleteDialogOpen}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{t('budget.deleteConfirm.title')}</AlertDialogTitle>
            <AlertDialogDescription>
              {t('budget.deleteConfirm.description')}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>{t('budget.deleteConfirm.cancel')}</AlertDialogCancel>
            <AlertDialogAction
              onClick={handleConfirmDelete}
              className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
              disabled={deleteMutation.isPending}
            >
              {deleteMutation.isPending ? (
                <Loader2 className="w-4 h-4 mr-2 animate-spin" />
              ) : null}
              {t('budget.deleteConfirm.confirm')}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>

      {/* Budget Overlap Dialog */}
      <AlertDialog open={overlapDialogOpen} onOpenChange={setOverlapDialogOpen}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle className="flex items-center gap-2">
              <AlertTriangle className="h-5 w-5 text-warning" />
              Budget Already Exists
            </AlertDialogTitle>
            <AlertDialogDescription>
              {overlappingBudget && (
                <div className="space-y-2 mt-2">
                  <p>
                    You already have an active budget for <strong>{overlappingBudget.category_name}</strong> in the period{" "}
                    <strong>
                      {new Date(overlappingBudget.start_date).toLocaleDateString(locale)} →{" "}
                      {new Date(overlappingBudget.end_date).toLocaleDateString(locale)}
                    </strong>
                    .
                  </p>
                  <p className="text-sm text-muted-foreground">
                    Current budget: <strong>{formatCurrency(overlappingBudget.amount, locale)}</strong>
                  </p>
                </div>
              )}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel onClick={() => setOverlapDialogOpen(false)}>
              {t('common.cancel')}
            </AlertDialogCancel>
            <Button
              variant="outline"
              onClick={() => {
                if (overlappingBudget) {
                  handleEdit(overlappingBudget);
                }
                setOverlapDialogOpen(false);
              }}
            >
              Update Existing Budget
            </Button>
            <AlertDialogAction
              onClick={() => {
                setOverlapDialogOpen(false);
                // User can manually change the month/period and try again
              }}
            >
              Choose Different Period
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </PageContainer>
  );
}
