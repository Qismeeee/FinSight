import { useState, useEffect } from "react";
import { PageContainer } from "@/components/layout/PageContainer";
import { Button } from "@/components/ui/button";
import { Plus, Loader2 } from "lucide-react";
import { SavingsGoalCard } from "@/components/goals/SavingsGoalCard";
import { CreateGoalDialog } from "@/components/goals/CreateGoalDialog";
import { useToast } from "@/hooks/use-toast";
import { EmptyState } from "@/components/ui/empty-state";
import { getGoals, createGoal as createGoalApi, updateGoal as updateGoalApi, Goal } from "@/services/goalService";
import { BUDGET_API_URL } from "@/utils/api";

interface SavingsGoal {
  id: string;
  name: string;
  target_amount: number;
  current_amount: number;
  monthly_target?: number;
  target_date?: string;
  category?: string;
  achieved: boolean;
}

export default function SavingsGoals() {
  const [goals, setGoals] = useState<SavingsGoal[]>([]);
  const [loading, setLoading] = useState(true);
  const [dialogOpen, setDialogOpen] = useState(false);
  const { toast } = useToast();

  useEffect(() => {
    fetchGoals();
  }, []);

  const fetchGoals = async () => {
    try {
      const data = await getGoals();
      setGoals(data || []);
    } catch (error: any) {
      console.error('Error fetching goals:', error);
      toast({
        title: "Lỗi",
        description: "Không thể tải mục tiêu tiết kiệm",
        variant: "destructive",
      });
    } finally {
      setLoading(false);
    }
  };

  const createGoal = async (goalData: any) => {
    try {
      await createGoalApi(goalData);

      toast({
        title: "Thành công",
        description: "Đã tạo mục tiêu tiết kiệm mới",
      });
      fetchGoals();
    } catch (error: any) {
      console.error('Error creating goal:', error);
      toast({
        title: "Lỗi",
        description: error.message || "Không thể tạo mục tiêu",
        variant: "destructive",
      });
    }
  };

  const updateGoalAmount = async (goalId: string, additionalAmount: number) => {
    try {
      const goal = goals.find(g => g.id === goalId);
      if (!goal) return;

      const newAmount = goal.current_amount + additionalAmount;
      const achieved = newAmount >= goal.target_amount;

      await updateGoalApi(goalId, { 
        current_amount: newAmount,
        achieved: achieved,
      });

      if (achieved && !goal.achieved) {
        const token = localStorage.getItem('access_token');
        await fetch(`${BUDGET_API_URL}/notifications`, {
          method: 'POST',
          headers: {
            'Authorization': `Bearer ${token}`,
            'Content-Type': 'application/json'
          },
          body: JSON.stringify({
            goal_id: goalId,
            message: `Chúc mừng! Bạn đã đạt được mục tiêu "${goal.name}"`,
            type: 'achievement'
          })
        });
      }

      toast({
        title: achieved ? "🎉 Chúc mừng!" : "Thành công",
        description: achieved 
          ? `Bạn đã đạt được mục tiêu "${goal.name}"!` 
          : "Đã cập nhật tiến độ tiết kiệm",
      });
      fetchGoals();
    } catch (error: any) {
      console.error('Error updating goal:', error);
      toast({
        title: "Lỗi",
        description: "Không thể cập nhật mục tiêu",
        variant: "destructive",
      });
    }
  };

  const editGoal = (goal: SavingsGoal) => {
    toast({
      title: "Chức năng đang phát triển",
      description: "Tính năng chỉnh sửa sẽ được thêm vào sau",
    });
  };

  if (loading) {
    return (
      <PageContainer title="Mục tiêu tiết kiệm">
        <div className="flex items-center justify-center h-96">
          <Loader2 className="h-8 w-8 animate-spin text-primary" />
        </div>
      </PageContainer>
    );
  }

  return (
    <PageContainer
      title="Mục tiêu tiết kiệm"
      description="Đặt và theo dõi các mục tiêu tài chính của bạn"
      action={
        <Button onClick={() => setDialogOpen(true)}>
          <Plus className="h-4 w-4 mr-2" />
          Tạo mục tiêu
        </Button>
      }
    >
      {goals.length === 0 ? (
        <EmptyState
          title="Chưa có mục tiêu nào"
          description="Hãy tạo mục tiêu tiết kiệm đầu tiên của bạn"
          action={{
            label: "Tạo mục tiêu đầu tiên",
            onClick: () => setDialogOpen(true)
          }}
        />
      ) : (
        <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
          {goals.map((goal) => (
            <SavingsGoalCard
              key={goal.id}
              goal={goal}
              onUpdate={updateGoalAmount}
              onEdit={editGoal}
            />
          ))}
        </div>
      )}

      <CreateGoalDialog
        open={dialogOpen}
        onOpenChange={setDialogOpen}
        onSubmit={createGoal}
      />
    </PageContainer>
  );
}
