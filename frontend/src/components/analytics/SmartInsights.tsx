import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { AlertTriangle, TrendingUp, TrendingDown, Lightbulb, CheckCircle } from "lucide-react";

interface Insight {
  id: string;
  type: 'warning' | 'success' | 'info' | 'tip';
  title: string;
  description: string;
  priority: 'high' | 'medium' | 'low';
}

interface SmartInsightsProps {
  insights: Insight[];
}

export function SmartInsights({ insights }: SmartInsightsProps) {
  const getIcon = (type: string) => {
    switch (type) {
      case 'warning':
        return <AlertTriangle className="h-5 w-5" />;
      case 'success':
        return <CheckCircle className="h-5 w-5" />;
      case 'tip':
        return <Lightbulb className="h-5 w-5" />;
      default:
        return <TrendingUp className="h-5 w-5" />;
    }
  };

  const getVariant = (type: string) => {
    switch (type) {
      case 'warning':
        return 'destructive';
      default:
        return 'default';
    }
  };

  const sortedInsights = [...insights].sort((a, b) => {
    const priorityOrder = { high: 0, medium: 1, low: 2 };
    return priorityOrder[a.priority] - priorityOrder[b.priority];
  });

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Lightbulb className="h-5 w-5 text-primary" />
          Insights thông minh
        </CardTitle>
        <CardDescription>
          Phân tích và gợi ý dựa trên dữ liệu tài chính của bạn
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {sortedInsights.length === 0 ? (
          <p className="text-sm text-muted-foreground text-center py-4">
            Chưa có insight nào. Hãy tiếp tục ghi nhận giao dịch để nhận được phân tích!
          </p>
        ) : (
          sortedInsights.map((insight) => (
            <Alert key={insight.id} variant={getVariant(insight.type)}>
              <div className="flex items-start gap-3">
                {getIcon(insight.type)}
                <div className="flex-1">
                  <AlertTitle className="mb-1">{insight.title}</AlertTitle>
                  <AlertDescription>{insight.description}</AlertDescription>
                </div>
              </div>
            </Alert>
          ))
        )}
      </CardContent>
    </Card>
  );
}
