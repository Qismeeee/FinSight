import jsPDF from 'jspdf';
import autoTable from 'jspdf-autotable';
import * as XLSX from 'xlsx';
import { formatCurrency } from './format';

export const exportToPDF = (data: {
  title: string;
  dateRange: string;
  stats: Array<{ label: string; value: string }>;
  categoryData: Array<{ category: string; amount: number; percentage: number }>;
  monthlyData: Array<{ month: string; income: number; expense: number }>;
}) => {
  const doc = new jsPDF();
  
  // Title
  doc.setFontSize(20);
  doc.text(data.title, 14, 20);
  
  // Date range
  doc.setFontSize(12);
  doc.text(data.dateRange, 14, 30);
  
  // Stats summary
  doc.setFontSize(14);
  doc.text('Tổng quan', 14, 45);
  
  const statsData = data.stats.map(stat => [stat.label, stat.value]);
  autoTable(doc, {
    startY: 50,
    head: [['Chỉ số', 'Giá trị']],
    body: statsData,
  });
  
  // Category spending
  const yPos = (doc as unknown as { lastAutoTable: { finalY: number } }).lastAutoTable.finalY + 10;
  doc.setFontSize(14);
  doc.text('Chi tiêu theo danh mục', 14, yPos);
  
  const categoryTableData = data.categoryData.map(item => [
    item.category,
    formatCurrency(item.amount),
    `${item.percentage.toFixed(1)}%`
  ]);
  
  autoTable(doc, {
    startY: yPos + 5,
    head: [['Danh mục', 'Số tiền', 'Tỷ lệ']],
    body: categoryTableData,
  });
  
  // Monthly data (if fits on page)
  const yPos2 = (doc as unknown as { lastAutoTable: { finalY: number } }).lastAutoTable.finalY + 10;
  if (yPos2 < 250) {
    doc.setFontSize(14);
    doc.text('Thu chi theo tháng', 14, yPos2);
    
    const monthlyTableData = data.monthlyData.slice(-6).map(item => [
      item.month,
      formatCurrency(item.income),
      formatCurrency(item.expense),
      formatCurrency(item.income - item.expense)
    ]);
    
    autoTable(doc, {
      startY: yPos2 + 5,
      head: [['Tháng', 'Thu nhập', 'Chi tiêu', 'Tiết kiệm']],
      body: monthlyTableData,
    });
  }
  
  // Save
  doc.save(`bao-cao-tai-chinh-${Date.now()}.pdf`);
};

export const exportToExcel = (data: {
  stats: Array<{ label: string; value: string }>;
  categoryData: Array<{ category: string; amount: number; percentage: number; budget?: number }>;
  monthlyData: Array<{ month: string; income: number; expense: number }>;
  savingsData: Array<{ month: string; rate: number; amount: number }>;
}) => {
  const workbook = XLSX.utils.book_new();
  
  // Stats sheet
  const statsData = data.stats.map(stat => ({
    'Chỉ số': stat.label,
    'Giá trị': stat.value
  }));
  const statsSheet = XLSX.utils.json_to_sheet(statsData);
  XLSX.utils.book_append_sheet(workbook, statsSheet, 'Tổng quan');
  
  // Category sheet
  const categoryData = data.categoryData.map(item => ({
    'Danh mục': item.category,
    'Số tiền': item.amount,
    'Ngân sách': item.budget,
    'Tỷ lệ (%)': item.percentage.toFixed(1)
  }));
  const categorySheet = XLSX.utils.json_to_sheet(categoryData);
  XLSX.utils.book_append_sheet(workbook, categorySheet, 'Chi tiêu');
  
  // Monthly sheet
  const monthlyData = data.monthlyData.map(item => ({
    'Tháng': item.month,
    'Thu nhập': item.income,
    'Chi tiêu': item.expense,
    'Tiết kiệm': item.income - item.expense
  }));
  const monthlySheet = XLSX.utils.json_to_sheet(monthlyData);
  XLSX.utils.book_append_sheet(workbook, monthlySheet, 'Thu chi');
  
  // Savings sheet
  const savingsData = data.savingsData.map(item => ({
    'Tháng': item.month,
    'Tỷ lệ tiết kiệm (%)': item.rate.toFixed(1),
    'Số tiền tiết kiệm': item.amount
  }));
  const savingsSheet = XLSX.utils.json_to_sheet(savingsData);
  XLSX.utils.book_append_sheet(workbook, savingsSheet, 'Tiết kiệm');
  
  // Save
  XLSX.writeFile(workbook, `bao-cao-tai-chinh-${Date.now()}.xlsx`);
};
