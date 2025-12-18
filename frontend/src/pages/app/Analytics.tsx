import { PageContainer } from "@/components/layout/PageContainer";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Download, FileText, FileSpreadsheet, Loader2 } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { formatCurrency } from "@/utils/format";
import { useToast } from "@/hooks/use-toast";
import {
  getMonthlyIncomeExpense,
  getCategoryAnalysis,
  type MonthlyData,
  type CategoryAnalysis,
} from "@/services/analyticsService";
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  BarChart,
  Bar,
} from "recharts";
import jsPDF from "jspdf";
import "jspdf-autotable";
import * as XLSX from "xlsx";

const COLORS = {
  income: "#10B981",
  expense: "#EF4444",
  primary: "#3B82F6",
};

const PIE_COLORS = [
  "#3B82F6",
  "#10B981",
  "#F59E0B",
  "#EF4444",
  "#8B5CF6",
  "#EC4899",
  "#06B6D4",
  "#84CC16",
  "#F97316",
  "#6366F1",
];

const renderCategoryContent = (
  categories: CategoryAnalysis[] | null | undefined
) => {
  if (categories && categories.length > 0) {
    return categories.map((category) => (
      <Card key={`${category.category}-${category.amount}`} className="p-4">
        <div className="flex items-center justify-between mb-2">
          <span className="font-semibold">{category.category}</span>
          <span className="text-sm font-medium">
            {formatCurrency(category.amount)}
          </span>
        </div>
        <Progress value={category.percentage} className="h-2" />
      </Card>
    ));
  }
  return (
    <Card className="p-6 text-center text-muted-foreground">
      Chưa có dữ liệu
    </Card>
  );
};

export default function Analytics() {
  const { toast } = useToast();

  const { data: monthlyData = [], isLoading: monthlyLoading } = useQuery<
    MonthlyData[]
  >({
    queryKey: ["monthlyData"],
    queryFn: () => getMonthlyIncomeExpense(12),
  });

  const { data: categories = [], isLoading: categoriesLoading } = useQuery<
    CategoryAnalysis[]
  >({
    queryKey: ["categories"],
    queryFn: () => getCategoryAnalysis(),
  });

  const isLoading = monthlyLoading || categoriesLoading;

  const totalExpenses = monthlyData.reduce((sum, m) => sum + m.expense, 0) || 0;
  const totalIncome = monthlyData.reduce((sum, m) => sum + m.income, 0) || 0;
  const netBalance = totalIncome - totalExpenses;

  const pieData = categories.map((cat, index) => ({
    name: cat.category,
    value: cat.amount,
    color: PIE_COLORS[index % PIE_COLORS.length],
  }));

  const exportToPDF = () => {
    try {
      const doc = new jsPDF();
      doc.setFont("helvetica");
      doc.setFontSize(20);
      doc.text("Bao cao tai chinh", 20, 20);

      doc.setFontSize(12);
      doc.text(`Tong thu nhap: ${formatCurrency(totalIncome)}`, 20, 35);
      doc.text(`Tong chi tieu: ${formatCurrency(totalExpenses)}`, 20, 45);
      doc.text(`So du rong: ${formatCurrency(netBalance)}`, 20, 55);

      if (categories.length > 0) {
        const tableData = categories.map((c) => [
          c.category,
          formatCurrency(c.amount),
          `${c.percentage.toFixed(1)}%`,
        ]);

        (doc as unknown as { autoTable: (options: object) => void }).autoTable({
          head: [["Danh muc", "So tien", "Ty le"]],
          body: tableData,
          startY: 70,
        });
      }

      if (monthlyData.length > 0) {
        const currentY =
          (
            doc as unknown as { lastAutoTable?: { finalY?: number } }
          ).lastAutoTable?.finalY || 70;
        const monthlyTableData = monthlyData.map((m) => [
          m.month,
          formatCurrency(m.income),
          formatCurrency(m.expense),
          formatCurrency(m.income - m.expense),
        ]);

        (doc as unknown as { autoTable: (options: object) => void }).autoTable({
          head: [["Thang", "Thu nhap", "Chi tieu", "Tiet kiem"]],
          body: monthlyTableData,
          startY: currentY + 10,
        });
      }

      doc.save("bao-cao-tai-chinh.pdf");

      toast({
        title: "Xuất PDF thành công",
        description: "Báo cáo đã được tải xuống.",
      });
    } catch (error) {
      console.error("PDF export error:", error);
      toast({
        title: "Lỗi xuất PDF",
        description: "Không thể xuất báo cáo. Vui lòng thử lại.",
        variant: "destructive",
      });
    }
  };

  const exportToExcel = () => {
    try {
      const summaryData = [
        { "Thống kê": "Tổng thu nhập", "Giá trị": totalIncome },
        { "Thống kê": "Tổng chi tiêu", "Giá trị": totalExpenses },
        { "Thống kê": "Số dư ròng", "Giá trị": netBalance },
      ];
      const ws = XLSX.utils.json_to_sheet(summaryData);

      const categoryData = categories.map((c) => ({
        "Danh mục": c.category,
        "Số tiền": c.amount,
        "Tỷ lệ (%)": c.percentage,
      }));
      const ws2 = XLSX.utils.json_to_sheet(categoryData);

      const monthlySheetData = monthlyData.map((m) => ({
        Tháng: m.month,
        "Thu nhập": m.income,
        "Chi tiêu": m.expense,
        "Tiết kiệm": m.income - m.expense,
      }));
      const ws3 = XLSX.utils.json_to_sheet(monthlySheetData);

      const wb = XLSX.utils.book_new();
      XLSX.utils.book_append_sheet(wb, ws, "Tổng quan");
      XLSX.utils.book_append_sheet(wb, ws2, "Chi tiêu danh mục");
      XLSX.utils.book_append_sheet(wb, ws3, "Thu chi theo tháng");

      XLSX.writeFile(wb, "bao-cao-tai-chinh.xlsx");

      toast({
        title: "Xuất Excel thành công",
        description: "Báo cáo đã được tải xuống.",
      });
    } catch (error) {
      console.error("Excel export error:", error);
      toast({
        title: "Lỗi xuất Excel",
        description: "Không thể xuất báo cáo. Vui lòng thử lại.",
        variant: "destructive",
      });
    }
  };

  if (isLoading) {
    return (
      <PageContainer title="Phân tích & Báo cáo">
        <div className="flex items-center justify-center h-64">
          <Loader2 className="h-8 w-8 animate-spin text-primary" />
        </div>
      </PageContainer>
    );
  }

  return (
    <PageContainer
      title="Phân tích & Báo cáo"
      description="Xem tổng quan chi tiêu và thu nhập của bạn"
      action={
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button className="bg-gradient-primary">
              <Download className="w-4 h-4 mr-2" />
              Xuất báo cáo
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent>
            <DropdownMenuItem onClick={exportToPDF}>
              <FileText className="w-4 h-4 mr-2" /> Xuất PDF
            </DropdownMenuItem>
            <DropdownMenuItem onClick={exportToExcel}>
              <FileSpreadsheet className="w-4 h-4 mr-2" /> Xuất Excel
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      }
    >
      <Tabs defaultValue="overview" className="space-y-6">
        <TabsList className="grid w-full grid-cols-3">
          <TabsTrigger value="overview">Tổng quan</TabsTrigger>
          <TabsTrigger value="categories">Danh mục</TabsTrigger>
          <TabsTrigger value="trends">Xu hướng</TabsTrigger>
        </TabsList>

        <TabsContent value="overview" className="space-y-4">
          <div className="grid sm:grid-cols-3 gap-4">
            <Card className="p-6">
              <p className="text-sm text-muted-foreground mb-2">
                Tổng chi tiêu
              </p>
              <p className="text-2xl font-bold text-red-500">
                {formatCurrency(totalExpenses)}
              </p>
            </Card>
            <Card className="p-6">
              <p className="text-sm text-muted-foreground mb-2">
                Tổng thu nhập
              </p>
              <p className="text-2xl font-bold text-green-500">
                {formatCurrency(totalIncome)}
              </p>
            </Card>
            <Card className="p-6">
              <p className="text-sm text-muted-foreground mb-2">Số dư ròng</p>
              <p
                className={`text-2xl font-bold ${netBalance >= 0 ? "text-green-500" : "text-red-500"}`}
              >
                {formatCurrency(netBalance)}
              </p>
            </Card>
          </div>

          <Card className="p-6">
            <h3 className="text-lg font-semibold mb-4">So sánh thu chi theo tháng</h3>
            {monthlyData.length > 0 ? (
              <ResponsiveContainer width="100%" height={300}>
                <BarChart data={monthlyData}>
                  <CartesianGrid strokeDasharray="3 3" className="opacity-30" />
                  <XAxis
                    dataKey="month"
                    tick={{ fontSize: 12 }}
                    tickLine={false}
                  />
                  <YAxis
                    tickFormatter={(value) =>
                      value >= 1000000
                        ? `${(value / 1000000).toFixed(0)}M`
                        : `${(value / 1000).toFixed(0)}K`
                    }
                    tick={{ fontSize: 12 }}
                    tickLine={false}
                    axisLine={false}
                  />
                  <Tooltip
                    formatter={(value: number) => formatCurrency(value)}
                    labelStyle={{ fontWeight: "bold" }}
                    contentStyle={{
                      borderRadius: "8px",
                      border: "1px solid #e5e7eb",
                    }}
                  />
                  <Legend />
                  <Bar
                    dataKey="income"
                    name="Thu nhập"
                    fill={COLORS.income}
                    radius={[4, 4, 0, 0]}
                  />
                  <Bar
                    dataKey="expense"
                    name="Chi tiêu"
                    fill={COLORS.expense}
                    radius={[4, 4, 0, 0]}
                  />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-[300px] flex items-center justify-center text-muted-foreground">
                Chưa có dữ liệu
              </div>
            )}
          </Card>
        </TabsContent>

        <TabsContent value="categories" className="space-y-4">
          <div className="grid lg:grid-cols-2 gap-6">
            <Card className="p-6">
              <h3 className="text-lg font-semibold mb-4">Phân bổ chi tiêu theo danh mục</h3>
              {pieData.length > 0 ? (
                <ResponsiveContainer width="100%" height={350}>
                  <PieChart>
                    <Pie
                      data={pieData}
                      cx="50%"
                      cy="50%"
                      innerRadius={60}
                      outerRadius={120}
                      paddingAngle={2}
                      dataKey="value"
                      label={({ name, percent }) =>
                        `${name} (${(percent * 100).toFixed(0)}%)`
                      }
                      labelLine={{ strokeWidth: 1 }}
                    >
                      {pieData.map((entry, index) => (
                        <Cell key={`cell-${index}`} fill={entry.color} />
                      ))}
                    </Pie>
                    <Tooltip
                      formatter={(value: number) => formatCurrency(value)}
                      contentStyle={{
                        borderRadius: "8px",
                        border: "1px solid #e5e7eb",
                      }}
                    />
                  </PieChart>
                </ResponsiveContainer>
              ) : (
                <div className="h-[350px] flex items-center justify-center text-muted-foreground">
                  Chưa có dữ liệu
                </div>
              )}
            </Card>

            <div className="space-y-3">
              <h3 className="text-lg font-semibold">Chi tiết danh mục</h3>
              {renderCategoryContent(categories)}
            </div>
          </div>
        </TabsContent>

        <TabsContent value="trends" className="space-y-4">
          <Card className="p-6">
            <h3 className="text-lg font-semibold mb-4">Xu hướng thu chi 12 tháng</h3>
            {monthlyData.length > 0 ? (
              <ResponsiveContainer width="100%" height={400}>
                <LineChart data={monthlyData}>
                  <CartesianGrid strokeDasharray="3 3" className="opacity-30" />
                  <XAxis
                    dataKey="month"
                    tick={{ fontSize: 12 }}
                    tickLine={false}
                  />
                  <YAxis
                    tickFormatter={(value) =>
                      value >= 1000000
                        ? `${(value / 1000000).toFixed(0)}M`
                        : `${(value / 1000).toFixed(0)}K`
                    }
                    tick={{ fontSize: 12 }}
                    tickLine={false}
                    axisLine={false}
                  />
                  <Tooltip
                    formatter={(value: number) => formatCurrency(value)}
                    labelStyle={{ fontWeight: "bold" }}
                    contentStyle={{
                      borderRadius: "8px",
                      border: "1px solid #e5e7eb",
                    }}
                  />
                  <Legend />
                  <Line
                    type="monotone"
                    dataKey="income"
                    stroke={COLORS.income}
                    strokeWidth={3}
                    dot={{ fill: COLORS.income, strokeWidth: 2, r: 4 }}
                    activeDot={{ r: 6, strokeWidth: 0 }}
                    name="Thu nhập"
                  />
                  <Line
                    type="monotone"
                    dataKey="expense"
                    stroke={COLORS.expense}
                    strokeWidth={3}
                    dot={{ fill: COLORS.expense, strokeWidth: 2, r: 4 }}
                    activeDot={{ r: 6, strokeWidth: 0 }}
                    name="Chi tiêu"
                  />
                </LineChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-[400px] flex items-center justify-center text-muted-foreground">
                Chưa có dữ liệu
              </div>
            )}
          </Card>

          <Card className="p-6">
            <h3 className="text-lg font-semibold mb-4">Tích lũy theo thời gian</h3>
            {monthlyData.length > 0 ? (
              <ResponsiveContainer width="100%" height={300}>
                <LineChart
                  data={monthlyData.map((item, index) => {
                    const cumulativeSavings = monthlyData
                      .slice(0, index + 1)
                      .reduce((sum, m) => sum + (m.income - m.expense), 0);
                    return {
                      ...item,
                      savings: item.income - item.expense,
                      cumulativeSavings,
                    };
                  })}
                >
                  <CartesianGrid strokeDasharray="3 3" className="opacity-30" />
                  <XAxis
                    dataKey="month"
                    tick={{ fontSize: 12 }}
                    tickLine={false}
                  />
                  <YAxis
                    tickFormatter={(value) =>
                      value >= 1000000
                        ? `${(value / 1000000).toFixed(0)}M`
                        : value >= 1000
                          ? `${(value / 1000).toFixed(0)}K`
                          : `${value}`
                    }
                    tick={{ fontSize: 12 }}
                    tickLine={false}
                    axisLine={false}
                  />
                  <Tooltip
                    formatter={(value: number) => formatCurrency(value)}
                    labelStyle={{ fontWeight: "bold" }}
                    contentStyle={{
                      borderRadius: "8px",
                      border: "1px solid #e5e7eb",
                    }}
                  />
                  <Legend />
                  <Line
                    type="monotone"
                    dataKey="savings"
                    stroke={COLORS.primary}
                    strokeWidth={2}
                    dot={{ fill: COLORS.primary, strokeWidth: 2, r: 3 }}
                    name="Tiết kiệm tháng"
                  />
                  <Line
                    type="monotone"
                    dataKey="cumulativeSavings"
                    stroke={COLORS.income}
                    strokeWidth={3}
                    strokeDasharray="5 5"
                    dot={{ fill: COLORS.income, strokeWidth: 2, r: 3 }}
                    name="Tích lũy"
                  />
                </LineChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-[300px] flex items-center justify-center text-muted-foreground">
                Chưa có dữ liệu
              </div>
            )}
          </Card>
        </TabsContent>
      </Tabs>
    </PageContainer>
  );
}
