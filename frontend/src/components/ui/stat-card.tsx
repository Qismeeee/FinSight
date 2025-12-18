import { Card } from "./card";
import { cn } from "@/lib/utils";
import { TrendingUp, TrendingDown } from "lucide-react";

interface StatCardProps {
  label: string;
  value: string | number;
  icon?: React.ReactNode;
  trend?: "up" | "down";
  className?: string;
}

export function StatCard({ label, value, icon, trend, className }: StatCardProps) {
  return (
    <Card className={cn("p-5 hover:shadow-md transition-shadow", className)}>
      <div className="flex items-start justify-between mb-3">
        {icon && (
          <div className="w-10 h-10 rounded-lg bg-primary/10 dark:bg-primary/20 flex items-center justify-center text-primary flex-shrink-0">
            {icon}
          </div>
        )}
        {trend && (
          <div className={cn(
            "w-6 h-6 rounded-full flex items-center justify-center",
            trend === "up" ? "bg-success/10 text-success" : "bg-destructive/10 text-destructive"
          )}>
            {trend === "up" ? <TrendingUp className="w-3.5 h-3.5" /> : <TrendingDown className="w-3.5 h-3.5" />}
          </div>
        )}
      </div>
      <p className="text-xs text-muted-foreground mb-1 font-medium">{label}</p>
      <p className={cn(
        "text-2xl font-bold",
        trend === "up" && "metric-positive",
        trend === "down" && "metric-negative",
        !trend && "metric-value dark:text-white"
      )}>{value}</p>
    </Card>
  );
}
