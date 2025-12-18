import { useState } from "react";
import { PageContainer } from "@/components/layout/PageContainer";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "@/i18n";
import { formatCurrency, formatDate } from "@/utils/format";
import {
  getAdminTransactions,
  type AdminTransactionsResponse,
} from "@/services/adminService";
import {
  Search,
  ChevronLeft,
  ChevronRight,
  Loader2,
  RefreshCw,
  Download,
} from "lucide-react";
import { DatePicker } from "@/components/ui/date-picker";

const ITEMS_PER_PAGE = 50;

export default function AdminTransactions() {
  const { t } = useTranslation();
  const [currentPage, setCurrentPage] = useState(0);
  const [searchTerm, setSearchTerm] = useState("");
  const [filterType, setFilterType] = useState<string>("all");
  const [userIdFilter, setUserIdFilter] = useState("");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");

  const { data, isLoading, error, refetch, isFetching } = useQuery({
    queryKey: [
      "adminTransactions",
      currentPage,
      searchTerm,
      filterType,
      userIdFilter,
      startDate,
      endDate,
    ],
    queryFn: () =>
      getAdminTransactions({
        skip: currentPage * ITEMS_PER_PAGE,
        limit: ITEMS_PER_PAGE,
        search: searchTerm || undefined,
        userId: userIdFilter || undefined,
        startDate: startDate || undefined,
        endDate: endDate || undefined,
      }),
  });

  const transactions = data?.transactions || [];
  const total = data?.total || 0;
  const totalPages = Math.ceil(total / ITEMS_PER_PAGE);

  const getTypeBadge = (type: string) => {
    const variants: Record<string, "default" | "secondary" | "outline"> = {
      income: "default",
      expense: "secondary",
      transfer: "outline",
    };
    return (
      <Badge variant={variants[type] || "outline"}>
        {t(`transactions.${type}`)}
      </Badge>
    );
  };

  const handleExport = () => {
    // TODO: Implement CSV export
    console.log("Export transactions");
  };

  const clearFilters = () => {
    setSearchTerm("");
    setFilterType("all");
    setUserIdFilter("");
    setStartDate("");
    setEndDate("");
    setCurrentPage(0);
  };

  const hasFilters = searchTerm || filterType !== "all" || userIdFilter || startDate || endDate;

  return (
    <PageContainer
      title={t("admin.transactions.title")}
      description={t("admin.transactions.description")}
      action={
        <div className="flex gap-2">
          <Button variant="outline" size="sm" onClick={() => refetch()}>
            <RefreshCw className={`h-4 w-4 mr-2 ${isFetching ? "animate-spin" : ""}`} />
            {t("common.refresh")}
          </Button>
          <Button variant="outline" size="sm" onClick={handleExport}>
            <Download className="h-4 w-4 mr-2" />
            {t("admin.transactions.export")}
          </Button>
        </div>
      }
    >
      {/* Filters */}
      <Card className="p-4 mb-6">
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
            <Input
              placeholder={t("admin.transactions.searchPlaceholder")}
              value={searchTerm}
              onChange={(e) => {
                setSearchTerm(e.target.value);
                setCurrentPage(0);
              }}
              className="pl-9"
            />
          </div>

          <Input
            placeholder={t("admin.transactions.userIdPlaceholder")}
            value={userIdFilter}
            onChange={(e) => {
              setUserIdFilter(e.target.value);
              setCurrentPage(0);
            }}
          />

          <DatePicker
            date={startDate ? new Date(startDate) : undefined}
            onDateChange={(date) => {
              setStartDate(date ? date.toISOString().split("T")[0] : "");
              setCurrentPage(0);
            }}
            placeholder={t("admin.transactions.startDate")}
          />

          <DatePicker
            date={endDate ? new Date(endDate) : undefined}
            onDateChange={(date) => {
              setEndDate(date ? date.toISOString().split("T")[0] : "");
              setCurrentPage(0);
            }}
            placeholder={t("admin.transactions.endDate")}
          />
        </div>

        {hasFilters && (
          <Button variant="ghost" size="sm" onClick={clearFilters} className="mt-2">
            {t("admin.transactions.clearFilters")}
          </Button>
        )}
      </Card>

      {/* Transactions Table */}
      <Card>
        {isLoading ? (
          <div className="flex items-center justify-center h-64">
            <Loader2 className="h-8 w-8 animate-spin text-primary" />
          </div>
        ) : error ? (
          <div className="p-6 text-center text-destructive">
            {t("admin.transactions.loadError")}
          </div>
        ) : (
          <>
            <div className="overflow-x-auto">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>{t("admin.transactions.date")}</TableHead>
                    <TableHead>{t("admin.transactions.user")}</TableHead>
                    <TableHead>{t("admin.transactions.desc")}</TableHead>
                    <TableHead>{t("admin.transactions.category")}</TableHead>
                    <TableHead>{t("admin.transactions.type")}</TableHead>
                    <TableHead className="text-right">{t("admin.transactions.amount")}</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {transactions.map((tx) => (
                    <TableRow key={tx.id}>
                      <TableCell className="whitespace-nowrap">
                        {tx.postedAt ? formatDate(tx.postedAt) : "N/A"}
                      </TableCell>
                      <TableCell>
                        <div>
                          <p className="font-medium text-sm">{tx.userEmail}</p>
                          <p className="text-xs text-muted-foreground truncate max-w-32">
                            {tx.userId}
                          </p>
                        </div>
                      </TableCell>
                      <TableCell>
                        <div>
                          <p className="font-medium">{tx.description}</p>
                          {tx.merchantName && (
                            <p className="text-xs text-muted-foreground">
                              {tx.merchantName}
                            </p>
                          )}
                        </div>
                      </TableCell>
                      <TableCell>
                        <Badge variant="outline">{tx.categoryName}</Badge>
                      </TableCell>
                      <TableCell>{getTypeBadge(tx.transactionType)}</TableCell>
                      <TableCell className="text-right">
                        <span
                          className={`font-semibold ${
                            tx.transactionType === "income"
                              ? "text-success"
                              : "text-destructive"
                          }`}
                        >
                          {tx.transactionType === "income" ? "+" : "-"}
                          {formatCurrency(tx.amount)}
                        </span>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>

            {/* Pagination */}
            <div className="flex items-center justify-between p-4 border-t">
              <p className="text-sm text-muted-foreground">
                {t("admin.transactions.showing", {
                  from: currentPage * ITEMS_PER_PAGE + 1,
                  to: Math.min((currentPage + 1) * ITEMS_PER_PAGE, total),
                  total,
                })}
              </p>
              <div className="flex gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => setCurrentPage((p) => Math.max(0, p - 1))}
                  disabled={currentPage === 0}
                >
                  <ChevronLeft className="h-4 w-4" />
                  {t("common.prev")}
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => setCurrentPage((p) => Math.min(totalPages - 1, p + 1))}
                  disabled={currentPage >= totalPages - 1}
                >
                  {t("common.next")}
                  <ChevronRight className="h-4 w-4" />
                </Button>
              </div>
            </div>
          </>
        )}
      </Card>
    </PageContainer>
  );
}
