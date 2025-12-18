import { useState } from "react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Sparkles, Loader2 } from "lucide-react";
import { useToast } from "@/hooks/use-toast";

const API_BASE_URL = `${import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'}/api/v1`;

// Define proper interfaces for financial data
interface MonthlyData {
  month: string;
  income: number;
  expenses: number;
  savings: number;
  balance: number;
}

interface CategoryData {
  category: string;
  amount: number;
  percentage: number;
  trend: 'up' | 'down' | 'stable';
}

interface SavingsData {
  date: string;
  amount: number;
  goal: number;
  percentage: number;
}

interface AIInsightsProps {
  monthlyData: MonthlyData[];
  categoryData: CategoryData[];
  savingsData: SavingsData[];
}

export function AIInsights({ monthlyData, categoryData, savingsData }: AIInsightsProps) {
  const [analysis, setAnalysis] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const { toast } = useToast();

  const getAIAnalysis = async () => {
    setLoading(true);
    try {
      const token = localStorage.getItem('access_token');
      const response = await fetch(`${API_BASE_URL}/analytics/ai-analysis`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          financialData: {
            monthlyData,
            categoryData,
            savingsData
          },
          analysisType: 'deep_analytics'
        })
      });

      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.detail || 'Failed to get AI analysis');
      }

      const data = await response.json();
      setAnalysis(data.analysis);
      toast({
        title: "Phân tích hoàn tất",
        description: "AI đã phân tích xong dữ liệu tài chính của bạn",
      });
    } catch (error: unknown) {
      console.error('Error getting AI analysis:', error);
      const errorMessage = error instanceof Error ? error.message : "Không thể lấy phân tích từ AI";
      toast({
        title: "Lỗi",
        description: errorMessage,
        variant: "destructive",
      });
    } finally {
      setLoading(false);
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Sparkles className="h-5 w-5 text-primary" />
          Phân tích AI sâu
        </CardTitle>
        <CardDescription>
          AI sẽ phân tích chi tiết dữ liệu tài chính và đưa ra lời khuyên cá nhân hóa
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {!analysis ? (
          <Button 
            onClick={getAIAnalysis} 
            disabled={loading}
            className="w-full"
          >
            {loading ? (
              <>
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                Đang phân tích...
              </>
            ) : (
              <>
                <Sparkles className="mr-2 h-4 w-4" />
                Phân tích với AI
              </>
            )}
          </Button>
        ) : (
          <>
            <div className="prose prose-sm max-w-none">
              <div className="whitespace-pre-wrap text-sm text-foreground">
                {analysis}
              </div>
            </div>
            <Button 
              onClick={getAIAnalysis} 
              disabled={loading}
              variant="outline"
              className="w-full"
            >
              Phân tích lại
            </Button>
          </>
        )}
      </CardContent>
    </Card>
  );
}
