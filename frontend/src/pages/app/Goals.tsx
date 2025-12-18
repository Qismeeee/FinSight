import { useState, useEffect, useCallback } from "react";
import { PageContainer } from "@/components/layout/PageContainer";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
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
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  getGoals,
  createGoal,
  updateGoal,
  deleteGoal,
  getTetPlan,
  type Goal,
} from "@/services/goalService";
import { formatCurrency } from "@/utils/format";
import { GOAL_CATEGORIES } from "@/utils/constants";
import {
  Plus,
  Calendar,
  Loader2,
  MoreHorizontal,
  Pencil,
  Trash2,
  PiggyBank,
  Target,
  Sparkles,
  PartyPopper,
  Trophy,
} from "lucide-react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { useTranslation } from "@/i18n";
import { DatePicker } from "@/components/ui/date-picker";
import { GoalForm } from "@/components/goals/GoalForm";
import { GoalMilestones } from "@/components/goals/GoalMilestones";

interface GoalFormData {
  name: string;
  target_amount: number;
  current_amount: number;
  target_date: string;
  category: string;
}

const getNextTetYear = () => {
  const now = new Date();
  const currentYear = now.getFullYear();
  const tetDate = new Date(currentYear, 1, 10);
  return now > tetDate ? currentYear + 1 : currentYear;
};

const ConfettiEffect = ({ show }: { show: boolean }) => {
  if (!show) return null;

  return (
    <div className="fixed inset-0 pointer-events-none z-50 overflow-hidden">
      {[...Array(50)].map((_, i) => (
        <div
          key={`confetti-${i}`}
          className="absolute animate-bounce"
          style={{
            left: `${Math.random() * 100}%`,
            top: `-20px`,
            animationDelay: `${Math.random() * 2}s`,
            animationDuration: `${2 + Math.random() * 3}s`,
          }}
        >
          <div
            className="w-3 h-3 rounded-full"
            style={{
              backgroundColor: ['#FFD700', '#FF6B6B', '#4ECDC4', '#45B7D1', '#96E6A1', '#DDA0DD'][
                Math.floor(Math.random() * 6)
              ],
              animation: `fall ${3 + Math.random() * 2}s linear forwards`,
            }}
          />
        </div>
      ))}
      <style>{`
        @keyframes fall {
          0% { transform: translateY(0) rotate(0deg); opacity: 1; }
          100% { transform: translateY(100vh) rotate(720deg); opacity: 0; }
        }
      `}</style>
    </div>
  );
};

const CelebrationBanner = ({ goalName, onClose, t }: { goalName: string; onClose: () => void; t: (key: string, params?: Record<string, string | number>) => string }) => {
  useEffect(() => {
    const timer = setTimeout(onClose, 5000);
    return () => clearTimeout(timer);
  }, [onClose]);

  return (
    <div className="fixed top-20 left-1/2 transform -translate-x-1/2 z-50 animate-in slide-in-from-top-5 fade-in duration-500">
      <Card className="p-4 bg-gradient-to-r from-yellow-400 via-orange-400 to-red-400 text-white shadow-2xl">
        <div className="flex items-center gap-3">
          <PartyPopper className="w-8 h-8 animate-bounce" />
          <div>
            <p className="font-bold text-lg">{t('goals.celebrate.bannerTitle')}</p>
            <p className="text-sm opacity-90">{t('goals.celebrate.bannerDescription', { name: goalName })}</p>
          </div>
          <Trophy className="w-8 h-8 animate-pulse" />
        </div>
      </Card>
    </div>
  );
};

export default function Goals() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const [isCreateOpen, setIsCreateOpen] = useState(false);
  const [isEditOpen, setIsEditOpen] = useState(false);
  const [isDeleteOpen, setIsDeleteOpen] = useState(false);
  const [isContributeOpen, setIsContributeOpen] = useState(false);
  const [selectedGoal, setSelectedGoal] = useState<Goal | null>(null);
  const [contributeAmount, setContributeAmount] = useState("");
  const [showConfetti, setShowConfetti] = useState(false);
  const [celebratedGoal, setCelebratedGoal] = useState<string | null>(null);
  const [formData, setFormData] = useState<GoalFormData>({
    name: "",
    target_amount: 0,
    current_amount: 0,
    target_date: "",
    category: "",
  });

  const { data: goals = [], isLoading: goalsLoading } = useQuery<Goal[]>({
    queryKey: ["goals"],
    queryFn: getGoals,
  });

  const { data: tetPlan, isLoading: tetLoading } = useQuery({
    queryKey: ["tetPlan"],
    queryFn: getTetPlan,
  });

  const createMutation = useMutation({
    mutationFn: createGoal,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["goals"] });
      queryClient.invalidateQueries({ queryKey: ["tetPlan"] });
      toast.success(t('goals.toasts.createSuccess'));
      setIsCreateOpen(false);
      resetForm();
    },
    onError: () => {
      toast.error(t('goals.toasts.createError'));
    },
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, data }: { id: string; data: Partial<Goal> }) =>
      updateGoal(id, data),
    onSuccess: (updatedGoal) => {
      queryClient.invalidateQueries({ queryKey: ["goals"] });
      queryClient.invalidateQueries({ queryKey: ["tetPlan"] });
      toast.success(t('goals.toasts.updateSuccess'));
      setIsEditOpen(false);
      setIsContributeOpen(false);
      setSelectedGoal(null);
      resetForm();

      if (updatedGoal.achieved || updatedGoal.current_amount >= updatedGoal.target_amount) {
        setShowConfetti(true);
        setCelebratedGoal(updatedGoal.name);
        setTimeout(() => setShowConfetti(false), 5000);
      }
    },
    onError: () => {
      toast.error(t('goals.toasts.updateError'));
    },
  });

  const deleteMutation = useMutation({
    mutationFn: deleteGoal,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["goals"] });
      queryClient.invalidateQueries({ queryKey: ["tetPlan"] });
      toast.success(t('goals.toasts.deleteSuccess'));
      setIsDeleteOpen(false);
      setSelectedGoal(null);
    },
    onError: () => {
      toast.error(t('goals.toasts.deleteError'));
    },
  });

  const isLoading = goalsLoading || tetLoading;

  const getCategoryIcon = (categoryId: string) => {
    return GOAL_CATEGORIES.find((c) => c.id === categoryId)?.icon || "🎯";
  };

  const getCategoryName = (categoryId: string) => {
    const cat = GOAL_CATEGORIES.find((c) => c.id === categoryId);
    return cat ? t(cat.key) : t('categories.other');
  };

  const getProgress = (current: number, target: number) => {
    if (target === 0) return 0;
    return Math.min(Math.round((current / target) * 100), 100);
  };

  const resetForm = () => {
    setFormData({
      name: "",
      target_amount: 0,
      current_amount: 0,
      target_date: "",
      category: "",
    });
    setContributeAmount("");
  };

  const handleCreateSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    createMutation.mutate({
      name: formData.name,
      target_amount: formData.target_amount,
      current_amount: formData.current_amount,
      target_date: formData.target_date || undefined,
      category: formData.category || undefined,
      achieved: false,
    });
  };

  const handleEditSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedGoal) return;

    const isAchieved = formData.current_amount >= formData.target_amount;
    updateMutation.mutate({
      id: selectedGoal.id,
      data: {
        name: formData.name,
        target_amount: formData.target_amount,
        current_amount: formData.current_amount,
        target_date: formData.target_date || undefined,
        category: formData.category || undefined,
        achieved: isAchieved,
      },
    });
  };

  const handleContributeSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedGoal) return;

    const amount = parseFloat(contributeAmount);
    if (isNaN(amount) || amount <= 0) {
      toast.error(t('goals.toasts.validationError'));
      return;
    }

    const newAmount = selectedGoal.current_amount + amount;
    const isAchieved = newAmount >= selectedGoal.target_amount;

    updateMutation.mutate({
      id: selectedGoal.id,
      data: {
        current_amount: newAmount,
        achieved: isAchieved,
      },
    });
  };

  const handleEditClick = (goal: Goal) => {
    setSelectedGoal(goal);
    setFormData({
      name: goal.name,
      target_amount: goal.target_amount,
      current_amount: goal.current_amount,
      target_date: goal.target_date || "",
      category: goal.category || "",
    });
    setIsEditOpen(true);
  };

  const handleDeleteClick = (goal: Goal) => {
    setSelectedGoal(goal);
    setIsDeleteOpen(true);
  };

  const handleContributeClick = (goal: Goal) => {
    setSelectedGoal(goal);
    setContributeAmount("");
    setIsContributeOpen(true);
  };

  const closeCelebration = useCallback(() => {
    setCelebratedGoal(null);
  }, []);

  const tetYear = getNextTetYear();

  if (isLoading) {
    return (
      <PageContainer title={t('goals.title')}>
        <div className="flex items-center justify-center h-64">
          <Loader2 className="h-8 w-8 animate-spin text-primary" />
        </div>
      </PageContainer>
    );
  }


  return (
    <PageContainer
      title={t('goals.title')}
      description={t('goals.description')}
      action={
        <Button className="bg-gradient-primary" onClick={() => setIsCreateOpen(true)}>
          <Plus className="w-4 h-4 mr-2" />
          {t('goals.createGoal')}
        </Button>
      }
    >
      <ConfettiEffect show={showConfetti} />
      {celebratedGoal && (
        <CelebrationBanner goalName={celebratedGoal} onClose={closeCelebration} t={t} />
      )}

      <Tabs defaultValue="goals" className="space-y-6">
        <TabsList className="grid w-full grid-cols-2">
          <TabsTrigger value="goals">{t('goals.tabs.all')}</TabsTrigger>
          <TabsTrigger value="tet">{t('goals.tabs.tet')}</TabsTrigger>
        </TabsList>

        <TabsContent value="goals" className="space-y-4">
          {goals.length === 0 ? (
            <Card className="p-8 text-center">
              <Target className="w-16 h-16 mx-auto text-muted-foreground mb-4" />
              <h3 className="text-lg font-semibold mb-2">{t('goals.emptyState.title')}</h3>
              <p className="text-muted-foreground mb-4">
                {t('goals.emptyState.description')}
              </p>
              <Button onClick={() => setIsCreateOpen(true)} className="bg-gradient-primary">
                <Plus className="w-4 h-4 mr-2" />
                {t('goals.emptyState.createCta')}
              </Button>
            </Card>
          ) : (
            goals.map((goal) => {
              const progress = getProgress(goal.current_amount, goal.target_amount);
              const remaining = Math.max(goal.target_amount - goal.current_amount, 0);
              const isCompleted = progress >= 100;

              return (
                <Card
                  key={goal.id}
                  className={`p-6 transition-all duration-300 hover:shadow-lg ${
                    isCompleted ? "ring-2 ring-success bg-success/5" : ""
                  }`}
                >
                  <div className="flex items-start justify-between mb-4">
                    <div className="flex items-center gap-3">
                      <div
                        className={`text-4xl transition-transform hover:scale-110 ${
                          isCompleted ? "animate-bounce" : ""
                        }`}
                      >
                        {isCompleted ? "🏆" : getCategoryIcon(goal.category || "")}
                      </div>
                      <div>
                        <div className="flex items-center gap-2">
                          <h3 className="text-lg font-semibold">{goal.name}</h3>
                          {isCompleted && (
                            <span className="inline-flex items-center gap-1 px-2 py-0.5 text-xs font-medium bg-success/20 text-success rounded-full">
                              <Sparkles className="w-3 h-3" />
                              {t('goals.achieved')}
                            </span>
                          )}
                        </div>
                        <p className="text-sm text-muted-foreground">
                          {getCategoryName(goal.category || "")}
                        </p>
                        {goal.target_date && (
                          <div className="flex items-center gap-1 text-sm text-muted-foreground mt-1">
                            <Calendar className="w-4 h-4" />
                            <span>
                              {t('goals.card.targetDateLabel')}:{" "}
                              {new Date(goal.target_date).toLocaleDateString("vi-VN")}
                            </span>
                          </div>
                        )}
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      {!isCompleted && (
                        <Button
                          variant="outline"
                          size="sm"
                          className="text-primary hover:text-primary hover:bg-primary/10"
                          onClick={() => handleContributeClick(goal)}
                        >
                          <PiggyBank className="w-4 h-4 mr-1" />
                          {t('goals.card.contribute')}
                        </Button>
                      )}
                      <DropdownMenu>
                        <DropdownMenuTrigger asChild>
                          <Button variant="ghost" size="icon">
                            <MoreHorizontal className="w-4 h-4" />
                          </Button>
                        </DropdownMenuTrigger>
                        <DropdownMenuContent align="end">
                          <DropdownMenuItem onClick={() => handleEditClick(goal)}>
                            <Pencil className="w-4 h-4 mr-2" />
                            {t('goals.card.edit')}
                          </DropdownMenuItem>
                          <DropdownMenuItem
                            className="text-destructive focus:text-destructive"
                            onClick={() => handleDeleteClick(goal)}
                          >
                            <Trash2 className="w-4 h-4 mr-2" />
                            {t('goals.card.delete')}
                          </DropdownMenuItem>
                        </DropdownMenuContent>
                      </DropdownMenu>
                    </div>
                  </div>

                  <div className="space-y-3">
                    <div className="flex items-end justify-between">
                      <div>
                        <p className="text-sm text-muted-foreground">{t('goals.card.achieved')}</p>
                        <p className="text-2xl font-bold text-success">
                          {formatCurrency(goal.current_amount)}
                        </p>
                      </div>
                      <div className="text-right">
                        <p className="text-sm text-muted-foreground">{t('goals.card.target')}</p>
                        <p className="text-xl font-semibold">
                          {formatCurrency(goal.target_amount)}
                        </p>
                      </div>
                    </div>

                    <div className="space-y-2">
                      <div className="relative">
                        <Progress
                          value={progress}
                          className={`h-3 transition-all duration-500 ${
                            isCompleted ? "bg-success/20" : ""
                          }`}
                        />
                        {progress > 0 && progress < 100 && (
                          <div
                            className="absolute top-0 h-3 bg-gradient-to-r from-transparent via-white/30 to-transparent animate-pulse"
                            style={{
                              left: `${Math.max(progress - 10, 0)}%`,
                              width: "20%",
                            }}
                          />
                        )}
                      </div>
                      <div className="flex items-center justify-between text-sm">
                        <span className="text-muted-foreground">
                          {isCompleted
                            ? t('goals.card.completed')
                            : `${t('goals.card.remaining')}: ${formatCurrency(remaining)}`}
                        </span>
                        <span
                          className={`font-semibold ${
                            isCompleted ? "text-success" : "text-primary"
                          }`}
                        >
                          {progress}%
                        </span>
                      </div>
                    </div>
                  </div>
                </Card>
              );
            })
          )}
        </TabsContent>

        <TabsContent value="tet" className="space-y-6">
          {tetPlan ? (
            <>
              <Card className="p-6">
                <div className="text-center mb-6">
                  <div className="text-5xl mb-3">🧧</div>
                  <h2 className="text-2xl font-bold mb-2">{t('goals.tet.title', { year: tetYear })}</h2>
                  <p className="text-muted-foreground">
                    {t('goals.tet.subtitle')}
                  </p>
                </div>

                <div className="grid sm:grid-cols-3 gap-4 mb-6">
                  <div className="text-center p-4 bg-muted rounded-lg">
                    <p className="text-sm text-muted-foreground mb-1">
                      {t('goals.tet.estimatedCost')}
                    </p>
                    <p className="text-xl font-bold">
                      {formatCurrency(tetPlan.totalEstimate)}
                    </p>
                  </div>
                  <div className="text-center p-4 bg-success/10 rounded-lg">
                    <p className="text-sm text-muted-foreground mb-1">
                      {t('goals.tet.saved')}
                    </p>
                    <p className="text-xl font-bold text-success">
                      {formatCurrency(tetPlan.saved)}
                    </p>
                  </div>
                  <div className="text-center p-4 bg-primary/10 rounded-lg">
                    <p className="text-sm text-muted-foreground mb-1">
                      {t('goals.tet.monthlyNeeded')}
                    </p>
                    <p className="text-xl font-bold text-primary">
                      {formatCurrency(tetPlan.monthlyNeeded)}
                    </p>
                  </div>
                </div>

                <div className="space-y-2 mb-6">
                  <div className="flex items-center justify-between text-sm">
                    <span className="text-muted-foreground">{t('goals.tet.progressLabel')}</span>
                    <span className="font-semibold">
                      {getProgress(tetPlan.saved, tetPlan.totalEstimate)}%
                    </span>
                  </div>
                  <Progress
                    value={getProgress(tetPlan.saved, tetPlan.totalEstimate)}
                    className="h-3"
                  />
                </div>

                {tetPlan.breakdown && tetPlan.breakdown.length > 0 && (
                  <div className="space-y-3">
                    <h3 className="font-semibold text-sm text-muted-foreground">
                      {t('goals.tet.breakdown')}
                    </h3>
                    {tetPlan.breakdown.map((item, index) => (
                      <div
                        key={`tet-breakdown-${item.name}-${index}`}
                        className="flex items-center justify-between py-2 border-b last:border-0"
                      >
                        <span className="text-sm">{item.name}</span>
                        <span className="text-sm font-semibold">
                          {formatCurrency(item.amount)}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </Card>

              <Card className="p-5 bg-primary/5 border-primary/20">
                <div className="flex gap-3">
                  <div className="text-2xl">💡</div>
                  <div>
                    <h3 className="font-semibold mb-1">{t('goals.tet.tip')}</h3>
                    <p className="text-sm text-muted-foreground">
                      {t('goals.tet.tipText', { amount: formatCurrency(tetPlan.monthlyNeeded) })}
                    </p>
                  </div>
                </div>
              </Card>
            </>
          ) : (
            <Card className="p-8 text-center">
              <div className="text-5xl mb-4">🧧</div>
              <h3 className="text-lg font-semibold mb-2">{t('goals.tet.emptyTitle', { year: tetYear })}</h3>
              <p className="text-muted-foreground mb-4">
                {t('goals.tet.emptyDescription')}
              </p>
              <Button
                onClick={() => {
                  // Calculate default Tet date (Lunar New Year - typically late Jan to mid Feb)
                  // Use Feb 10 as default, user can adjust
                  const defaultTetDate = new Date(tetYear, 1, 10);
                  setFormData({
                    name: `Quỹ Tết ${tetYear}`,
                    target_amount: 0, // Let user input their own estimate
                    current_amount: 0,
                    target_date: defaultTetDate.toISOString().split('T')[0],
                    category: "tet",
                  });
                  setIsCreateOpen(true);
                }}
                className="bg-gradient-primary"
              >
                <Plus className="w-4 h-4 mr-2" />
                {t('goals.tet.createPlan')}
              </Button>
            </Card>
          )}
        </TabsContent>
      </Tabs>

      {/* Create Goal Dialog */}
      <Dialog open={isCreateOpen} onOpenChange={setIsCreateOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <Target className="w-5 h-5 text-primary" />
              {t('goals.form.createTitle')}
            </DialogTitle>
            <DialogDescription>
              {t('goals.form.createDescription')}
            </DialogDescription>
          </DialogHeader>
          <GoalForm
            onSubmit={(data) => {
              createMutation.mutate({
                name: data.name || '',
                target_amount: data.target_amount || 0,
                current_amount: data.current_amount || 0,
                target_date: data.target_date || undefined,
                category: data.category || undefined,
                priority: data.priority,
                icon: data.icon,
                color: data.color,
                achieved: false,
              });
            }}
            onCancel={() => setIsCreateOpen(false)}
          />
        </DialogContent>
      </Dialog>

      {/* Edit Goal Dialog */}
      <Dialog open={isEditOpen} onOpenChange={setIsEditOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <Pencil className="w-5 h-5 text-primary" />
              {t('goals.form.editTitle')}
            </DialogTitle>
            <DialogDescription>
              {t('goals.form.editDescription')}
            </DialogDescription>
          </DialogHeader>
          <GoalForm
            goal={selectedGoal || undefined}
            onSubmit={(data) => {
              if (!selectedGoal) return;
              const isAchieved = (data.current_amount || selectedGoal.current_amount) >= (data.target_amount || selectedGoal.target_amount);
              updateMutation.mutate({
                id: selectedGoal.id,
                data: {
                  ...data,
                  achieved: isAchieved,
                },
              });
            }}
            onCancel={() => setIsEditOpen(false)}
          />
        </DialogContent>
      </Dialog>

      {/* Contribute Dialog */}
      <Dialog open={isContributeOpen} onOpenChange={setIsContributeOpen}>
        <DialogContent className="sm:max-w-[400px]">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <PiggyBank className="w-5 h-5 text-primary" />
              {t('goals.contribute.title')}
            </DialogTitle>
            <DialogDescription>
              {selectedGoal && (
                <>
                  {t('goals.contribute.goalLabel')}: <strong>{selectedGoal.name}</strong>
                  <br />
                  {t('goals.contribute.currentLabel')}: {formatCurrency(selectedGoal.current_amount)} /{" "}
                  {formatCurrency(selectedGoal.target_amount)}
                </>
              )}
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={handleContributeSubmit} className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="contribute_amount">{t('goals.contribute.amountLabel')}</Label>
              <Input
                id="contribute_amount"
                type="number"
                placeholder="1000000"
                value={contributeAmount}
                onChange={(e) => setContributeAmount(e.target.value)}
                required
                min={1}
                autoFocus
              />
              {selectedGoal && contributeAmount && (
                <p className="text-sm text-muted-foreground">
                  {t('goals.contribute.afterContribution')}:{" "}
                  <span className="font-medium text-success">
                    {formatCurrency(
                      selectedGoal.current_amount + (parseFloat(contributeAmount) || 0)
                    )}
                  </span>
                </p>
              )}
            </div>

            <div className="flex gap-2">
              {[100000, 500000, 1000000, 5000000].map((amount) => (
                <Button
                  key={amount}
                  type="button"
                  variant="outline"
                  size="sm"
                  className="flex-1 text-xs"
                  onClick={() => setContributeAmount(amount.toString())}
                >
                  {amount >= 1000000
                    ? `${amount / 1000000}M`
                    : `${amount / 1000}K`}
                </Button>
              ))}
            </div>

            <Button
              type="submit"
              className="w-full bg-gradient-primary"
              disabled={updateMutation.isPending}
            >
              {updateMutation.isPending && (
                <Loader2 className="w-4 h-4 mr-2 animate-spin" />
              )}
              <PiggyBank className="w-4 h-4 mr-2" />
              {t('goals.contribute.submit')}
            </Button>
          </form>
        </DialogContent>
      </Dialog>

      {/* Delete Confirmation Dialog */}
      <AlertDialog open={isDeleteOpen} onOpenChange={setIsDeleteOpen}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{t('goals.deleteConfirm.title')}</AlertDialogTitle>
            <AlertDialogDescription>
              {t('goals.deleteConfirm.description', { name: selectedGoal?.name || '' })}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>{t('goals.deleteConfirm.cancel')}</AlertDialogCancel>
            <AlertDialogAction
              onClick={() => selectedGoal && deleteMutation.mutate(selectedGoal.id)}
              className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
            >
              {deleteMutation.isPending && (
                <Loader2 className="w-4 h-4 mr-2 animate-spin" />
              )}
              {t('goals.deleteConfirm.confirm')}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </PageContainer>
  );
}
