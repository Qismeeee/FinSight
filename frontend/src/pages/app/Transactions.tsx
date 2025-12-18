import { useEffect, useState } from "react";
import type { Transaction } from "@/types";
import { PageContainer } from "@/components/layout/PageContainer";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { useTranslation } from "@/i18n";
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
import { Textarea } from "@/components/ui/textarea";
import {
  getAllTransactions,
  createTransaction,
  updateTransaction,
  deleteTransaction,
} from "@/services/transactionService";
import { formatCurrency, formatDate } from "@/utils/format";
import {
  EXPENSE_CATEGORIES,
  INCOME_CATEGORIES,
  ACCOUNT_TYPES,
} from "@/utils/constants";
import {
  Plus,
  Search,
  Filter,
  Loader2,
  MoreHorizontal,
  Edit,
  Trash,
  ChevronDown,
} from "lucide-react";
import { EmptyState } from "@/components/ui/empty-state";
import { DatePicker } from "@/components/ui/date-picker";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { SearchHelp } from "@/components/transactions/SearchHelp";

const ITEMS_PER_PAGE = 10;

const TransactionTypeColor = (type: "income" | "expense" | "transfer") => {
  return type === "income" ? "text-success" : "text-destructive";
};

const defaultFormData = {
  type: "expense" as "income" | "expense" | "transfer",
  amount: "",
  category: "",
  account: "",
  description: "",
  note: "",
  date: new Date().toISOString().split("T")[0],
};

export default function Transactions() {
  const queryClient = useQueryClient();
  const { t } = useTranslation();
  const [searchTerm, setSearchTerm] = useState("");
  const [filterCategory, setFilterCategory] = useState("all");
  const [filterType, setFilterType] = useState<string>("all");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [isDialogOpen, setIsDialogOpen] = useState(false);
  const [editingTransaction, setEditingTransaction] =
    useState<Transaction | null>(null);
  const [deleteDialogOpen, setDeleteDialogOpen] = useState(false);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [displayCount, setDisplayCount] = useState(ITEMS_PER_PAGE);
  const [formData, setFormData] = useState(defaultFormData);

  const {
    data: transactionsResponse,
    isLoading,
    error,
  } = useQuery({
    queryKey: [
      "transactions",
      searchTerm,
      filterCategory,
      filterType,
      startDate,
      endDate,
      displayCount,
    ],
    queryFn: () =>
      getAllTransactions({
        search: searchTerm || undefined,
        category_id: filterCategory !== "all" ? filterCategory : undefined,
        transaction_type: filterType !== "all" ? (filterType as "income" | "expense" | "transfer") : undefined,
        start_date: startDate || undefined,
        end_date: endDate || undefined,
        limit: displayCount,
        skip: 0,
      }),
    // Debounce search to avoid too many requests
    enabled: true,
  });

  const transactions = transactionsResponse?.transactions || [];
  const total = transactionsResponse?.total || 0;

  useEffect(() => {
    if (error) {
      toast.error(t("transactions.toasts.loadError") + ": " + error.message);
    }
  }, [error, t]);

  const createMutation = useMutation({
    mutationFn: createTransaction,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["transactions"] });
      queryClient.invalidateQueries({ queryKey: ["dashboardStats"] });
      queryClient.invalidateQueries({ queryKey: ["recentTransactions"] });
      toast.success(t("transactions.toasts.createSuccess"));
      handleCloseDialog();
    },
    onError: (error: Error) =>
      toast.error(t("transactions.toasts.createError") + ": " + error.message),
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, data }: { id: string; data: Partial<Transaction> }) =>
      updateTransaction(id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["transactions"] });
      queryClient.invalidateQueries({ queryKey: ["dashboardStats"] });
      queryClient.invalidateQueries({ queryKey: ["recentTransactions"] });
      toast.success(t("transactions.toasts.updateSuccess"));
      handleCloseDialog();
    },
    onError: (error: Error) =>
      toast.error(t("transactions.toasts.updateError") + ": " + error.message),
  });

  const deleteMutation = useMutation({
    mutationFn: deleteTransaction,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["transactions"] });
      queryClient.invalidateQueries({ queryKey: ["dashboardStats"] });
      queryClient.invalidateQueries({ queryKey: ["recentTransactions"] });
      toast.success(t("transactions.toasts.deleteSuccess"));
      setDeleteDialogOpen(false);
      setDeletingId(null);
    },
    onError: (error: Error) =>
      toast.error(t("transactions.toasts.deleteError") + ": " + error.message),
  });

  const displayedTransactions = transactions;
  const hasMore = total > displayCount;

  const handleCloseDialog = () => {
    setIsDialogOpen(false);
    setEditingTransaction(null);
    setFormData(defaultFormData);
  };

  const handleEdit = (transaction: Transaction) => {
    setEditingTransaction(transaction);
    setFormData({
      type: transaction.transaction_type,
      amount: transaction.amount.toString(),
      category: transaction.category_id,
      account: transaction.account_id,
      description: transaction.description,
      note: transaction.notes || "",
      date: transaction.transaction_date.split("T")[0],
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

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (
      !formData.amount ||
      !formData.account ||
      !formData.description
    ) {
      toast.error(t("common.fillAllFields"));
      return;
    }

    const transactionData = {
      transaction_type: formData.type,
      amount: Number.parseFloat(formData.amount),
      category_id: formData.category || undefined,
      account_id: formData.account,
      description: formData.description,
      notes: formData.note,
      transaction_date: formData.date,
      merchant_name: null,
    };

    if (editingTransaction) {
      updateMutation.mutate({
        id: editingTransaction.id,
        data: transactionData,
      });
    } else {
      createMutation.mutate(transactionData);
    }
  };

  const handleLoadMore = () => {
    setDisplayCount((prev) => prev + ITEMS_PER_PAGE);
  };

  const getCategoryName = (categoryId: string, type: string) => {
    const categories =
      type === "income" ? INCOME_CATEGORIES : EXPENSE_CATEGORIES;
    const cat = categories.find((c) => c.id === categoryId);
    return cat ? t(cat.key) : categoryId;
  };

  const getCategoryIcon = (categoryId: string, type: string) => {
    const categories =
      type === "income" ? INCOME_CATEGORIES : EXPENSE_CATEGORIES;
    return categories.find((c) => c.id === categoryId)?.icon || "💰";
  };

  const clearFilters = () => {
    setSearchTerm("");
    setFilterCategory("all");
    setFilterType("all");
    setStartDate("");
    setEndDate("");
    setDisplayCount(ITEMS_PER_PAGE);
  };

  const isFiltering =
    searchTerm ||
    filterCategory !== "all" ||
    filterType !== "all" ||
    startDate ||
    endDate;

  const renderTransactionsContent = () => {
    if (isLoading && transactions.length === 0) {
      return (
        <div className="flex flex-col items-center justify-center py-20 gap-4">
          <Loader2 className="w-10 h-10 animate-spin text-primary" />
          <p className="text-muted-foreground">{t("common.loading")}</p>
        </div>
      );
    }

    if (transactions.length === 0) {
      return (
        <EmptyState
          icon="📝"
          title={isFiltering ? t("transactions.noTransactions") : t("transactions.noTransactions")}
          description={
            isFiltering
              ? t("common.noData")
              : t("transactions.addDesc")
          }
          action={
            isFiltering
              ? { label: t("transactions.clearFilters"), onClick: clearFilters }
              : { label: t("transactions.addNew"), onClick: () => setIsDialogOpen(true) }
          }
        />
      );
    }

    return (
      <>
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="bg-muted/50">
                <tr>
                  <th className="text-left p-4 text-sm font-medium">{t("transactions.date")}</th>
                  <th className="text-left p-4 text-sm font-medium">{t("transactions.description")}</th>
                  <th className="text-left p-4 text-sm font-medium hidden sm:table-cell">
                    {t("transactions.category")}
                  </th>
                  <th className="text-left p-4 text-sm font-medium hidden md:table-cell">
                    {t("transactions.account")}
                  </th>
                  <th className="text-right p-4 text-sm font-medium">
                    {t("transactions.amount")}
                  </th>
                  <th className="text-center p-4 text-sm font-medium w-12">
                    {t("common.back").toLowerCase() === "quay lại" ? "Thao tác" : "Actions"}
                  </th>
                </tr>
              </thead>
              <tbody>
                {transactions.map((transaction) => (
                  <tr
                    key={transaction.id}
                    className="border-b border-border hover:bg-muted/30 transition-colors"
                  >
                    <td className="p-4 text-sm whitespace-nowrap">
                      {formatDate(transaction.transaction_date)}
                    </td>
                    <td className="p-4">
                      <div className="flex items-center gap-2">
                        <span className="text-xl">
                          {getCategoryIcon(
                            transaction.category_id,
                            transaction.transaction_type
                          )}
                        </span>
                        <div>
                          <p className="text-sm font-medium">
                            {transaction.description}
                          </p>
                          {transaction.notes && (
                            <p className="text-xs text-muted-foreground">
                              {transaction.notes}
                            </p>
                          )}
                        </div>
                      </div>
                    </td>
                    <td className="p-4 text-sm hidden sm:table-cell">
                      <Badge variant="outline">
                        {transaction.category_name || getCategoryName(
                          transaction.category_id,
                          transaction.transaction_type
                        )}
                      </Badge>
                    </td>
                    <td className="p-4 text-sm text-muted-foreground hidden md:table-cell">
                      {(() => {
                        const acc = ACCOUNT_TYPES.find(
                          (a) => a.id === transaction.account_id
                        );
                        return acc ? t(acc.key) : transaction.account_id;
                      })()}
                    </td>
                    <td className="p-4 text-right">
                      <span
                        className={`text-sm font-semibold whitespace-nowrap ${TransactionTypeColor(transaction.transaction_type)}`}
                      >
                        {transaction.transaction_type === "income" ? "+" : "-"}
                        {formatCurrency(transaction.amount)}
                      </span>
                    </td>
                    <td className="p-4 text-center">
                      <DropdownMenu>
                        <DropdownMenuTrigger asChild>
                          <Button
                            variant="ghost"
                            size="icon"
                            className="h-8 w-8"
                          >
                            <MoreHorizontal className="h-4 w-4" />
                          </Button>
                        </DropdownMenuTrigger>
                        <DropdownMenuContent align="end">
                          <DropdownMenuItem
                            onClick={() => handleEdit(transaction)}
                          >
                            <Edit className="h-4 w-4 mr-2" />
                            {t("common.edit")}
                          </DropdownMenuItem>
                          <DropdownMenuItem
                            onClick={() => handleDeleteClick(transaction.id)}
                            className="text-destructive focus:text-destructive"
                          >
                            <Trash className="h-4 w-4 mr-2" />
                            {t("common.delete")}
                          </DropdownMenuItem>
                        </DropdownMenuContent>
                      </DropdownMenu>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        {total > transactions.length && (
          <div className="flex justify-center mt-4">
            <Button variant="outline" onClick={handleLoadMore}>
              <ChevronDown className="w-4 h-4 mr-2" />
              {t("transactions.loadMore")} ({total - displayCount} {t("transactions.title").toLowerCase()})
            </Button>
          </div>
        )}

        <div className="text-center text-sm text-muted-foreground mt-2">
          {t("transactions.displayed")} {transactions.length} / {total}{" "}
          {t("transactions.title").toLowerCase()}
        </div>
      </>
    );
  };

  const isPending =
    createMutation.isPending ||
    updateMutation.isPending ||
    deleteMutation.isPending;

  return (
    <PageContainer
      title={t("transactions.title")}
      description={t("transactions.subtitle")}
      action={
        <Dialog open={isDialogOpen} onOpenChange={setIsDialogOpen}>
          <DialogTrigger asChild>
            <Button className="bg-gradient-primary">
              <Plus className="w-4 h-4 mr-2" />
              {t("transactions.addNew")}
            </Button>
          </DialogTrigger>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>
                {editingTransaction
                  ? t("transactions.edit")
                  : t("transactions.addNew")}
              </DialogTitle>
              <DialogDescription>
                {editingTransaction
                  ? t("transactions.editDesc")
                  : t("transactions.addDesc")}
              </DialogDescription>
            </DialogHeader>
            <form onSubmit={handleSubmit} className="space-y-4">
              <div className="space-y-2">
                <Label>{t("transactions.type")}</Label>
                <Select
                  value={formData.type}
                  onValueChange={(value) =>
                    setFormData({
                      ...formData,
                      type: value as "income" | "expense" | "transfer",
                      category: "",
                    })
                  }
                >
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="income">{t("transactions.income")}</SelectItem>
                    <SelectItem value="expense">{t("transactions.expense")}</SelectItem>
                    <SelectItem value="transfer">{t("transactions.transfer")}</SelectItem>
                  </SelectContent>
                </Select>
              </div>

              <div className="space-y-2">
                <Label>{t("transactions.amountLabel")}</Label>
                <Input
                  type="number"
                  placeholder="500000"
                  value={formData.amount}
                  onChange={(e) =>
                    setFormData({ ...formData, amount: e.target.value })
                  }
                  required
                />
              </div>

              <div className="space-y-2">
                <Label>{t("transactions.category")}</Label>
                <Select
                  value={formData.category}
                  onValueChange={(value) =>
                    setFormData({ ...formData, category: value })
                  }
                >
                  <SelectTrigger>
                    <SelectValue placeholder={t("transactions.categoryPlaceholder")} />
                  </SelectTrigger>
                  <SelectContent>
                    {(formData.type === "income"
                      ? INCOME_CATEGORIES
                      : EXPENSE_CATEGORIES
                    ).map((cat) => (
                      <SelectItem key={cat.id} value={cat.id}>
                        {cat.icon} {t(cat.key)}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              <div className="space-y-2">
                <Label>{t("transactions.account")}</Label>
                <Select
                  value={formData.account}
                  onValueChange={(value) =>
                    setFormData({ ...formData, account: value })
                  }
                >
                  <SelectTrigger>
                    <SelectValue placeholder={t("transactions.accountPlaceholder")} />
                  </SelectTrigger>
                  <SelectContent>
                    {ACCOUNT_TYPES.map((acc) => (
                      <SelectItem key={acc.id} value={acc.id}>
                        {acc.icon} {t(acc.key)}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              <div className="space-y-2">
                <Label>{t("transactions.dateLabel")}</Label>
                <DatePicker
                  date={formData.date ? new Date(formData.date) : undefined}
                  onDateChange={(date) =>
                    setFormData({
                      ...formData,
                      date: date ? date.toISOString().split("T")[0] : new Date().toISOString().split("T")[0],
                    })
                  }
                  placeholder={t("transactions.datePlaceholder")}
                />
              </div>

              <div className="space-y-2">
                <Label>{t("transactions.description")}</Label>
                <Input
                  placeholder={t("transactions.descriptionPlaceholder")}
                  value={formData.description}
                  onChange={(e) =>
                    setFormData({ ...formData, description: e.target.value })
                  }
                  required
                />
              </div>

              <div className="space-y-2">
                <Label>{t("transactions.note")}</Label>
                <Textarea
                  placeholder={t("transactions.notePlaceholder")}
                  rows={3}
                  value={formData.note}
                  onChange={(e) =>
                    setFormData({ ...formData, note: e.target.value })
                  }
                />
              </div>

              <div className="flex gap-2">
                <Button
                  type="button"
                  variant="outline"
                  className="flex-1"
                  onClick={handleCloseDialog}
                >
                  {t("common.cancel")}
                </Button>
                <Button
                  type="submit"
                  className="flex-1 bg-gradient-primary"
                  disabled={isPending}
                >
                  {isPending ? (
                    <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                  ) : null}
                  {editingTransaction ? t("common.save") : t("transactions.addNew")}
                </Button>
              </div>
            </form>
          </DialogContent>
        </Dialog>
      }
    >
      {/* Advanced Filters */}
      <div className="space-y-3 mb-6">
        <div className="flex flex-col sm:flex-row gap-3">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
            <Input
              placeholder={t("transactions.searchPlaceholder")}
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="pl-9"
            />
          </div>
          {searchTerm && <SearchHelp />}
          <Select value={filterType} onValueChange={setFilterType}>
            <SelectTrigger className="w-full sm:w-40">
              <SelectValue placeholder={t("transactions.type")} />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">{t("transactions.filterAllTypes")}</SelectItem>
              <SelectItem value="income">{t("transactions.income")}</SelectItem>
              <SelectItem value="expense">{t("transactions.expense")}</SelectItem>
              <SelectItem value="transfer">{t("transactions.transfer")}</SelectItem>
            </SelectContent>
          </Select>
          <Select value={filterCategory} onValueChange={setFilterCategory}>
            <SelectTrigger className="w-full sm:w-48">
              <Filter className="w-4 h-4 mr-2" />
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">{t("transactions.filterAllCategories")}</SelectItem>
              {[...EXPENSE_CATEGORIES, ...INCOME_CATEGORIES].map((cat) => (
                <SelectItem key={cat.id} value={cat.id}>
                  {cat.icon} {t(cat.key)}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        <div className="flex flex-col sm:flex-row gap-3 items-end">
          <div className="flex-1 sm:flex-initial">
            <Label className="text-xs text-muted-foreground mb-1 block">
              {t("transactions.startDate")}
            </Label>
            <DatePicker
              date={startDate ? new Date(startDate) : undefined}
              onDateChange={(date) =>
                setStartDate(date ? date.toISOString().split("T")[0] : "")
              }
              placeholder={t("transactions.datePlaceholder")}
              className="w-full sm:w-52"
            />
          </div>
          <div className="flex-1 sm:flex-initial">
            <Label className="text-xs text-muted-foreground mb-1 block">
              {t("transactions.endDate")}
            </Label>
            <DatePicker
              date={endDate ? new Date(endDate) : undefined}
              onDateChange={(date) =>
                setEndDate(date ? date.toISOString().split("T")[0] : "")
              }
              placeholder={t("transactions.datePlaceholder")}
              className="w-full sm:w-52"
            />
          </div>
          {isFiltering && (
            <Button
              variant="ghost"
              size="sm"
              onClick={clearFilters}
              className="text-muted-foreground"
            >
              {t("transactions.clearFilters")}
            </Button>
          )}
        </div>
      </div>

      {/* Transactions List */}
      {renderTransactionsContent()}

      {/* Delete Confirmation Dialog */}
      <AlertDialog open={deleteDialogOpen} onOpenChange={setDeleteDialogOpen}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{t("transactions.deleteConfirmTitle")}</AlertDialogTitle>
            <AlertDialogDescription>
              {t("transactions.deleteConfirmDesc")}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>{t("common.cancel")}</AlertDialogCancel>
            <AlertDialogAction
              onClick={handleConfirmDelete}
              className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
              disabled={deleteMutation.isPending}
            >
              {deleteMutation.isPending ? (
                <Loader2 className="w-4 h-4 mr-2 animate-spin" />
              ) : null}
              {t("common.delete")}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </PageContainer>
  );
}
