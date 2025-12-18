import { useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Target, TrendingUp, Calendar, Plus, Home, GraduationCap, AlertCircle, Gift, Car, Plane, Heart } from "lucide-react";
import { formatCurrency } from "@/utils/format";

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

interface SavingsGoalCardProps {
  goal: SavingsGoal;
  onUpdate: (goalId: string, amount: number) => void;
  onEdit: (goal: SavingsGoal) => void;
}

export function SavingsGoalCard({ goal, onUpdate, onEdit }: SavingsGoalCardProps) {
  const [isDialogOpen, setIsDialogOpen] = useState(false);
  const [contributeAmount, setContributeAmount] = useState("");

  const progress = (goal.current_amount / goal.target_amount) * 100;
  const remaining = goal.target_amount - goal.current_amount;

  const getCategoryColor = (category?: string) => {
    switch (category) {
      case 'house': return 'bg-primary';
      case 'education': return 'bg-success';
      case 'emergency': return 'bg-destructive';
      case 'tet': return 'bg-warning';
      default: return 'bg-accent';
    }
  };

  const getCategoryIcon = (category?: string) => {
    switch (category) {
      case 'house': return <Home className="h-5 w-5 text-primary" />;
      case 'education': return <GraduationCap className="h-5 w-5 text-success" />;
      case 'emergency': return <AlertCircle className="h-5 w-5 text-destructive" />;
      case 'tet': return <Gift className="h-5 w-5 text-warning" />;
      case 'car': return <Car className="h-5 w-5 text-blue-500" />;
      case 'travel': return <Plane className="h-5 w-5 text-purple-500" />;
      case 'health': return <Heart className="h-5 w-5 text-pink-500" />;
      default: return <Target className="h-5 w-5 text-accent" />;
    }
  };

  return (
    <Card className="hover:shadow-lg transition-shadow">
      <CardHeader>
        <div className="flex items-start justify-between">
          <div className="flex-1">
            <CardTitle className="flex items-center gap-2 text-lg">
              {getCategoryIcon(goal.category)}
              {goal.name}
              {goal.achieved && (
                <Badge variant="default" className="ml-2">
                  Đã đạt
                </Badge>
              )}
            </CardTitle>
            {goal.category && (
              <div className="flex items-center gap-2 mt-2">
                <div className={`w-3 h-3 rounded-full ${getCategoryColor(goal.category)}`} />
                <span className="text-sm text-muted-foreground capitalize">{goal.category}</span>
              </div>
            )}
          </div>
          <Button variant="ghost" size="sm" onClick={() => onEdit(goal)}>
            Sửa
          </Button>
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="space-y-2">
          <div className="flex justify-between text-sm">
            <span className="text-muted-foreground">Tiến độ</span>
            <span className="font-medium">{progress.toFixed(1)}%</span>
          </div>
          <Progress value={progress} className="h-2" />
        </div>

        <div className="grid grid-cols-2 gap-4">
          <div>
            <p className="text-sm text-muted-foreground">Hiện tại</p>
            <p className="text-lg font-semibold text-primary">
              {formatCurrency(goal.current_amount)}
            </p>
          </div>
          <div>
            <p className="text-sm text-muted-foreground">Mục tiêu</p>
            <p className="text-lg font-semibold">
              {formatCurrency(goal.target_amount)}
            </p>
          </div>
        </div>

        {!goal.achieved && (
          <>
            <div className="p-3 bg-muted rounded-lg">
              <p className="text-sm text-muted-foreground">Còn thiếu</p>
              <p className="text-xl font-bold text-foreground">
                {formatCurrency(remaining)}
              </p>
            </div>

            {goal.monthly_target && (
              <div className="flex items-center gap-2 text-sm">
                <TrendingUp className="h-4 w-4 text-primary" />
                <span>Tiết kiệm mỗi tháng: </span>
                <span className="font-semibold">{formatCurrency(goal.monthly_target)}</span>
              </div>
            )}

            {goal.target_date && (
              <div className="flex items-center gap-2 text-sm">
                <Calendar className="h-4 w-4 text-primary" />
                <span>Hạn chót: </span>
                <span className="font-semibold">
                  {new Date(goal.target_date).toLocaleDateString('vi-VN')}
                </span>
              </div>
            )}

            <Button 
              className="w-full" 
              onClick={() => {
                setContributeAmount("");
                setIsDialogOpen(true);
              }}
            >
              <Plus className="h-4 w-4 mr-2" />
              Thêm tiền tiết kiệm
            </Button>

            <Dialog open={isDialogOpen} onOpenChange={setIsDialogOpen}>
              <DialogContent className="sm:max-w-[360px]">
                <DialogHeader>
                  <DialogTitle className="text-base">
                    Thêm tiền cho mục tiêu "{goal.name}"
                  </DialogTitle>
                  <DialogDescription>
                    Nhập số tiền bạn muốn thêm vào mục tiêu tiết kiệm này
                  </DialogDescription>
                </DialogHeader>
                <form
                  className="space-y-4"
                  onSubmit={(e) => {
                    e.preventDefault();
                    const value = parseFloat(contributeAmount);
                    if (!isNaN(value) && value > 0) {
                      onUpdate(goal.id, value);
                      setIsDialogOpen(false);
                    }
                  }}
                >
                  <div className="space-y-2">
                    <Label htmlFor={`amount-${goal.id}`}>Số tiền muốn thêm</Label>
                    <Input
                      id={`amount-${goal.id}`}
                      type="number"
                      min={0}
                      step="1000"
                      placeholder="1000000"
                      value={contributeAmount}
                      onChange={(e) => setContributeAmount(e.target.value)}
                      autoFocus
                      required
                    />
                  </div>
                  <Button type="submit" className="w-full bg-gradient-primary">
                    <Plus className="h-4 w-4 mr-2" />
                    Xác nhận thêm tiền
                  </Button>
                </form>
              </DialogContent>
            </Dialog>
          </>
        )}
      </CardContent>
    </Card>
  );
}