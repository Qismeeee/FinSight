import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Skeleton } from '@/components/ui/skeleton';
import { getGoalMilestones, GoalMilestone } from '@/services/goalService';
import { formatCurrency, formatDate } from '@/utils/format';
import { CheckCircle2, Circle, Calendar, Target } from 'lucide-react';
import { Progress } from '@/components/ui/progress';

interface GoalMilestonesProps {
  goalId: string;
}

export const GoalMilestones: React.FC<GoalMilestonesProps> = ({ goalId }) => {
  const { data: milestones, isLoading, error } = useQuery<GoalMilestone[]>({
    queryKey: ['goalMilestones', goalId],
    queryFn: () => getGoalMilestones(goalId),
    enabled: !!goalId,
  });

  if (isLoading) {
    return (
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Target className="w-5 h-5" />
            Milestones
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="space-y-3">
            {[1, 2, 3].map((i) => (
              <Skeleton key={i} className="h-16 w-full" />
            ))}
          </div>
        </CardContent>
      </Card>
    );
  }

  if (error || !milestones || milestones.length === 0) {
    return null;
  }

  const achievedCount = milestones.filter(m => m.achieved).length;
  const progress = milestones.length > 0 ? (achievedCount / milestones.length) * 100 : 0;

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between">
          <CardTitle className="flex items-center gap-2">
            <Target className="w-5 h-5" />
            Milestones
          </CardTitle>
          <span className="text-sm text-muted-foreground">
            {achievedCount} / {milestones.length} achieved
          </span>
        </div>
        <Progress value={progress} className="mt-2" />
      </CardHeader>
      <CardContent>
        <div className="space-y-4">
          {milestones.map((milestone, index) => (
            <div
              key={milestone.id}
              className="flex items-start gap-4 p-3 rounded-lg border bg-card hover:bg-accent/50 transition-colors"
            >
              <div className="flex-shrink-0 mt-1">
                {milestone.achieved ? (
                  <CheckCircle2 className="w-5 h-5 text-emerald-600 dark:text-emerald-400" />
                ) : (
                  <Circle className="w-5 h-5 text-muted-foreground" />
                )}
              </div>
              <div className="flex-1 min-w-0">
                <div className="flex items-center justify-between mb-1">
                  <p className="text-sm font-medium">
                    {milestone.description || `Milestone ${index + 1}`}
                  </p>
                  <span className="text-sm font-semibold text-primary">
                    {formatCurrency(milestone.target_amount)}
                  </span>
                </div>
                <div className="flex items-center gap-2 text-xs text-muted-foreground">
                  <Calendar className="w-3 h-3" />
                  <span>{formatDate(milestone.milestone_date)}</span>
                  {milestone.achieved && milestone.achieved_at && (
                    <>
                      <span>•</span>
                      <span>Achieved: {formatDate(milestone.achieved_at)}</span>
                    </>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  );
};

