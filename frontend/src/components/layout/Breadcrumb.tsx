import { Link, useLocation } from "react-router-dom";
import { ChevronRight, Home } from "lucide-react";

const routeNames: Record<string, string> = {
  "/app/dashboard": "Tổng quan",
  "/app/transactions": "Giao dịch",
  "/app/budget": "Ngân sách",
  "/app/analytics": "Phân tích",
  "/app/goals": "Mục tiêu",
  "/app/savings-goals": "Tiết kiệm",
  "/app/family": "Gia đình",
  "/app/assistant": "Trợ lý AI",
  "/app/settings": "Cài đặt",
  "/app/help": "Trợ giúp",
};

export function Breadcrumb() {
  const location = useLocation();
  const currentPath = location.pathname;
  const currentName = routeNames[currentPath] || "Trang";

  return (
    <nav className="flex items-center gap-2 text-sm">
      <Link 
        to="/app/dashboard"
        className="flex items-center gap-1 text-muted-foreground hover:text-primary transition-colors"
      >
        <Home className="h-4 w-4" />
      </Link>
      <ChevronRight className="h-4 w-4 text-muted-foreground/50" />
      <span className="font-medium text-foreground">{currentName}</span>
    </nav>
  );
}
