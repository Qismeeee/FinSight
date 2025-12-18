import { useEffect, useState } from "react";
import { PageContainer } from "@/components/layout/PageContainer";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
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
import { Label } from "@/components/ui/label";
import {
  getRecurringTransactions,
  createRecurringTransaction,
  updateRecurringTransaction,
  deleteRecurringTransaction,
  type RecurringTransaction,
  type RecurringTransactionCreate,
  type RecurrenceType,
} from "@/services/recurringService";
import { formatCurrency, formatDate } from "@/utils/format";
import { getCategories } from "@/services/categoryService";
import { NextOccurrences } from "@/components/recurring/NextOccurrences";
import { RecurringCalendar } from "@/components/recurring/RecurringCalendar";
import {
  Plus,
  Loader2,
  MoreHorizontal,
  Edit,
  Trash,
  Calendar,
  CalendarDays,
  CalendarRange,
  CalendarClock,
} from "lucide-react";
import { EmptyState } from "@/components/ui/empty-state";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { useTranslation } from "@/i18n";
import { DatePicker } from "@/components/ui/date-picker";

const RECURRENCE_ICONS: Record<RecurrenceType, typeof Calendar> = {
  daily: Calendar,
  weekly: CalendarDays,
  monthly: CalendarRange,
  yearly: CalendarClock,
};

const defaultFormData: RecurringTransactionCreate = {
  description: "",
  amount: 0,
  transaction_type: "expense",
  category_id: "",
  recurrence_type: "monthly",
  start_date: new Date().toISOString().split("T")[0],
  end_date: undefined,
};

export default function Recurring() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const [isDialogOpen, setIsDialogOpen] = useState(false);
  const [editingTransaction, setEditingTransaction] =
    useState<RecurringTransaction | null>(null);
  const [deleteDialogOpen, setDeleteDialogOpen] = useState(false);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [formData, setFormData] =
    useState<RecurringTransactionCreate>(defaultFormData);

  const {
    data: transactions,
    isLoading,
    error,
  } = useQuery<RecurringTransaction[]>({
    queryKey: ["recurringTransactions"],
    queryFn: getRecurringTransactions,
  });

  const {
    data: categories = [],
    isLoading: categoriesLoading,
  } = useQuery({
    queryKey: ["categories"],
    queryFn: () => getCategories({ include_system: true }),
  });

  useEffect(() => {
    if (error) {
      toast.error(t('recurring.toasts.loadError') + ": " + error.message);
    }
  }, [error, t]);

  const createMutation = useMutation({
    mutationFn: createRecurringTransaction,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["recurringTransactions"] });
      toast.success(t('recurring.toasts.createSuccess'));
      handleCloseDialog();
    },
    onError: (error: Error) =>
      toast.error(t('recurring.toasts.createError') + ": " + error.message),
  });

  const updateMutation = useMutation({
    mutationFn: ({
      id,
      data,
    }: {
      id: string;
      data: Partial<RecurringTransactionCreate> & { is_active?: boolean };
    }) => updateRecurringTransaction(id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["recurringTransactions"] });
      toast.success(t('recurring.toasts.updateSuccess'));
      handleCloseDialog();
    },
    onError: (error: Error) =>
      toast.error(t('recurring.toasts.updateError') + ": " + error.message),
  });

  const deleteMutation = useMutation({
    mutationFn: deleteRecurringTransaction,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["recurringTransactions"] });
      toast.success(t('recurring.toasts.deleteSuccess'));
      setDeleteDialogOpen(false);
      setDeletingId(null);
    },
    onError: (error: Error) =>
      toast.error(t('recurring.toasts.deleteError') + ": " + error.message),
  });

  const handleCloseDialog = () => {
    setIsDialogOpen(false);
    setEditingTransaction(null);
    setFormData(defaultFormData);
  };

  const handleEdit = (transaction: RecurringTransaction) => {
    setEditingTransaction(transaction);
    setFormData({
      description: transaction.description,
      amount: transaction.amount,
      transaction_type: transaction.transaction_type,
      category_id: transaction.category_id || "",
      recurrence_type: transaction.recurrence_type,
      start_date: transaction.start_date.split("T")[0],
      end_date: transaction.end_date?.split("T")[0],
    });
    setIsDialogOpen(true);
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

  const handleToggleActive = (transaction: RecurringTransaction) => {
    updateMutation.mutate({
      id: transaction.id,
      data: { is_active: !transaction.is_active },
    });
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!formData.amount || !formData.description) {
      toast.error(t('recurring.toasts.validationError'));
      return;
    }

    const data: RecurringTransactionCreate = {
      ...formData,
      amount: Number(formData.amount),
      category_id: formData.category_id || undefined,
      end_date: formData.end_date || undefined,
    };

    if (editingTransaction) {
      updateMutation.mutate({ id: editingTransaction.id, data });
    } else {
      createMutation.mutate(data);
    }
  };

  const getCategoryName = (categoryId: string | undefined, type: string) => {
    if (!categoryId) return t('common.uncategorized') || 'Uncategorized';
    
    const category = categories.find((c) => c.id === categoryId);
    if (!category) return t('common.uncategorized') || 'Uncategorized';
    
    // If category has category_type, validate it matches transaction type
    if (category.category_type && category.category_type !== type) {
      // Category type mismatch, but still return name (backend will validate)
      return category.name;
    }
    
    return category.name;
  };

  // Map icon keys to emojis
  const ICON_MAP: Record<string, string> = {
    movie: "🎬",
    medical: "🏥",
    receipt: "🧾",
    restaurant: "🍽️",
    car: "🚗",
    shopping_cart: "🛒",
    flight: "✈️",
    home: "🏠",
    school: "📚",
    security: "🛡️",
    card_giftcard: "🎁",
  };

  const getCategoryIcon = (categoryId: string | undefined, type: string) => {
    if (!categoryId) return "💰";
    
    const category = categories.find((c) => c.id === categoryId);
    if (!category?.icon) return "💰";
    
    // Check if icon is already an emoji
    if (/[\u{1F300}-\u{1F9FF}]/u.test(category.icon)) {
      return category.icon;
    }
    
    // Map icon key to emoji
    return ICON_MAP[category.icon.toLowerCase()] || "💰";
  };

  const isPending =
    createMutation.isPending ||
    updateMutation.isPending ||
    deleteMutation.isPending;

  const renderContent = () => {
    if (isLoading) {
      return (
        <div className="flex items-center justify-center h-64">
          <Loader2 className="h-8 w-8 animate-spin text-primary" />
        </div>
      );
    }

    if (!transactions || !Array.isArray(transactions) || transactions.length === 0) {
      return (
        <EmptyState
          icon="🔄"
          title={t('recurring.emptyState.title')}
          description={t('recurring.emptyState.description')}
          action={{
            label: t('recurring.emptyState.createCta'),
            onClick: () => setIsDialogOpen(true),
          }}
        />
      );
    }

    return (
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {transactions.map((transaction) => {
          const RecurrenceIcon = RECURRENCE_ICONS[transaction.recurrence_type];
          return (
            <Card
              key={transaction.id}
              className={`p-4 transition-all ${
                transaction.is_active ? "" : "opacity-60"
              }`}
            >
              <div className="flex items-start justify-between mb-4">
                <div className="flex items-center gap-3 flex-1 min-w-0">
                  <div className="flex-shrink-0 text-3xl">
                    {getCategoryIcon(
                      transaction.category_id,
                      transaction.transaction_type
                    )}
                  </div>
                  <div className="flex-1 min-w-0">
                    <h3 className="font-semibold text-base mb-1 truncate">
                      {transaction.description}
                    </h3>
                    <p className="text-xs text-muted-foreground">
                      {getCategoryName(
                        transaction.category_id,
                        transaction.transaction_type
                      )}
                    </p>
                  </div>
                </div>
                <DropdownMenu>
                  <DropdownMenuTrigger asChild>
                    <Button variant="ghost" size="icon" className="h-8 w-8">
                      <MoreHorizontal className="h-4 w-4" />
                    </Button>
                  </DropdownMenuTrigger>
                  <DropdownMenuContent align="end">
                    <DropdownMenuItem onClick={() => handleEdit(transaction)}>
                      <Edit className="h-4 w-4 mr-2" />
                      {t('common.edit')}
                    </DropdownMenuItem>
                    <DropdownMenuItem
                      onClick={() => handleDeleteClick(transaction.id)}
                      className="text-destructive focus:text-destructive"
                    >
                      <Trash className="h-4 w-4 mr-2" />
                      {t('common.delete')}
                    </DropdownMenuItem>
                  </DropdownMenuContent>
                </DropdownMenu>
              </div>

              <div
                className={`text-xl font-bold mb-3 ${
                  transaction.transaction_type === "income"
                    ? "text-success"
                    : "text-destructive"
                }`}
              >
                {transaction.transaction_type === "income" ? "+" : "-"}
                {formatCurrency(transaction.amount)}
              </div>

              <div className="flex items-center gap-2 mb-3">
                <Badge
                  variant="secondary"
                  className="flex items-center gap-1 text-xs"
                >
                  <RecurrenceIcon className="h-3 w-3" />
                  {t(`recurring.recurrenceLabels.${transaction.recurrence_type}`)}
                </Badge>
                {!transaction.is_active && (
                  <Badge variant="outline" className="text-xs">
                    {t('recurring.status.paused')}
                  </Badge>
                )}
              </div>

              <div className="text-xs text-muted-foreground mb-3">
                <p>{t('recurring.status.next')}: {formatDate(transaction.next_occurrence)}</p>
                {transaction.end_date && (
                  <p>{t('recurring.status.end')}: {formatDate(transaction.end_date)}</p>
                )}
              </div>

              <div className="flex items-center justify-between pt-3 border-t">
                <span className="text-xs text-muted-foreground">{t('recurring.status.active')}</span>
                <Switch
                  checked={transaction.is_active}
                  onCheckedChange={() => handleToggleActive(transaction)}
                  disabled={updateMutation.isPending}
                />
              </div>
              
              {/* Next Occurrences */}
              <div className="mt-4 pt-4 border-t">
                <NextOccurrences recurringId={transaction.id} count={12} />
              </div>
            </Card>
          );
        })}
      </div>
    );
  };

  return (
    <PageContainer
      title={t('recurring.title')}
      description={t('recurring.description')}
      action={
        <Dialog open={isDialogOpen} onOpenChange={setIsDialogOpen}>
          <DialogTrigger asChild>
            <Button className="bg-gradient-primary">
              <Plus className="w-4 h-4 mr-2" />
              {t('recurring.addNew')}
            </Button>
          </DialogTrigger>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>
                {editingTransaction
                  ? t('recurring.form.editTitle')
                  : t('recurring.form.createTitle')}
              </DialogTitle>
              <DialogDescription>
                {editingTransaction
                  ? "Cập nhật thông tin giao dịch định kỳ"
                  : "Thêm giao dịch định kỳ như lương, tiền thuê nhà hoặc đăng ký dịch vụ"}
              </DialogDescription>
            </DialogHeader>
            <form onSubmit={handleSubmit} className="space-y-4">
              <div className="space-y-2">
                <Label>{t('recurring.form.descriptionLabel')}</Label>
                <Input
                  placeholder={t('recurring.form.descriptionPlaceholder')}
                  value={formData.description}
                  onChange={(e) =>
                    setFormData({ ...formData, description: e.target.value })
                  }
                  required
                />
              </div>

              <div className="space-y-2">
                <Label>{t('recurring.form.amountLabel')}</Label>
                <Input
                  type="number"
                  placeholder="5000000"
                  value={formData.amount || ""}
                  onChange={(e) =>
                    setFormData({
                      ...formData,
                      amount: Number(e.target.value),
                    })
                  }
                  required
                />
              </div>

              <div className="space-y-2">
                <Label>{t('recurring.form.typeLabel')}</Label>
                <Select
                  value={formData.transaction_type}
                  onValueChange={(value: "income" | "expense") =>
                    setFormData({
                      ...formData,
                      transaction_type: value,
                      category_id: "",
                    })
                  }
                >
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem key="income" value="income">{t('recurring.form.income')}</SelectItem>
                    <SelectItem key="expense" value="expense">{t('recurring.form.expense')}</SelectItem>
                  </SelectContent>
                </Select>
              </div>

              <div className="space-y-2">
                <Label>{t('recurring.form.categoryLabel')}</Label>
                <Select
                  value={formData.category_id}
                  onValueChange={(value) =>
                    setFormData({ ...formData, category_id: value })
                  }
                >
                  <SelectTrigger>
                    <SelectValue placeholder={t('recurring.form.categoryPlaceholder')} />
                  </SelectTrigger>
                  <SelectContent>
                    {categoriesLoading ? (
                      <SelectItem key="loading" value="" disabled>Loading categories...</SelectItem>
                    ) : (
                      <>
                        {categories
                          .filter((cat) => {
                            // Filter by transaction type if category_type is available
                            if (cat.category_type) {
                              return cat.category_type === formData.transaction_type;
                            }
                            // If no category_type, show all (let backend validate)
                            return true;
                          })
                          .map((cat) => {
                            const icon = cat.icon && /[\u{1F300}-\u{1F9FF}]/u.test(cat.icon)
                              ? cat.icon
                              : "💰";
                            return (
                              <SelectItem key={cat.id} value={cat.id}>
                                <span className="flex items-center gap-2">
                                  <span>{icon}</span>
                                  <span>{cat.name}</span>
                                </span>
                              </SelectItem>
                            );
                          })}
                      </>
                    )}
                  </SelectContent>
                </Select>
              </div>

              <div className="space-y-2">
                <Label>{t('recurring.form.recurrenceLabel')}</Label>
                <Select
                  value={formData.recurrence_type}
                  onValueChange={(value: RecurrenceType) =>
                    setFormData({ ...formData, recurrence_type: value })
                  }
                >
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem key="daily" value="daily">{t('recurring.recurrenceLabels.daily')}</SelectItem>
                    <SelectItem key="weekly" value="weekly">{t('recurring.recurrenceLabels.weekly')}</SelectItem>
                    <SelectItem key="monthly" value="monthly">{t('recurring.recurrenceLabels.monthly')}</SelectItem>
                    <SelectItem key="yearly" value="yearly">{t('recurring.recurrenceLabels.yearly')}</SelectItem>
                  </SelectContent>
                </Select>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-2">
                  <Label>{t('recurring.form.startDateLabel')}</Label>
                  <DatePicker
                    date={formData.start_date ? new Date(formData.start_date) : undefined}
                    onDateChange={(date) =>
                      setFormData({
                        ...formData,
                        start_date: date ? date.toISOString().split("T")[0] : new Date().toISOString().split("T")[0],
                      })
                    }
                    placeholder="Chọn ngày bắt đầu"
                  />
                </div>
                <div className="space-y-2">
                  <Label>{t('recurring.form.endDateLabel')}</Label>
                  <DatePicker
                    date={formData.end_date ? new Date(formData.end_date) : undefined}
                    onDateChange={(date) =>
                      setFormData({
                        ...formData,
                        end_date: date ? date.toISOString().split("T")[0] : undefined,
                      })
                    }
                    placeholder="Chọn ngày kết thúc (tùy chọn)"
                  />
                </div>
              </div>

              <div className="flex gap-2">
                <Button
                  type="button"
                  variant="outline"
                  className="flex-1"
                  onClick={handleCloseDialog}
                >
                  {t('recurring.form.cancel')}
                </Button>
                <Button
                  type="submit"
                  className="flex-1 bg-gradient-primary"
                  disabled={isPending}
                >
                  {isPending && (
                    <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                  )}
                  {editingTransaction ? t('recurring.form.update') : t('recurring.form.create')}
                </Button>
              </div>
            </form>
          </DialogContent>
        </Dialog>
      }
    >
      {/* Calendar View */}
      <div className="mb-6">
        <RecurringCalendar />
      </div>

      {renderContent()}

      <AlertDialog open={deleteDialogOpen} onOpenChange={setDeleteDialogOpen}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{t('recurring.deleteConfirm.title')}</AlertDialogTitle>
            <AlertDialogDescription>
              {t('recurring.deleteConfirm.description')}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>{t('recurring.deleteConfirm.cancel')}</AlertDialogCancel>
            <AlertDialogAction
              onClick={handleConfirmDelete}
              className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
              disabled={deleteMutation.isPending}
            >
              {deleteMutation.isPending && (
                <Loader2 className="w-4 h-4 mr-2 animate-spin" />
              )}
              {t('recurring.deleteConfirm.confirm')}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </PageContainer>
  );
}
