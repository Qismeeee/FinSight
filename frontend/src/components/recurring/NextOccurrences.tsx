import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Skeleton } from '@/components/ui/skeleton';
import { getNextOccurrences, NextOccurrence } from '@/services/recurringService';
import { formatCurrency, formatDate } from '@/utils/format';
import { Calendar, TrendingUp, TrendingDown } from 'lucide-react';
import { Badge } from '@/components/ui/badge';

interface NextOccurrencesProps {
  recurringId: string;
  count?: number;
}

export const NextOccurrences: React.FC<NextOccurrencesProps> = ({ recurringId, count = 12 }) => {
  const { data: occurrences, isLoading, error } = useQuery<NextOccurrence[]>({
    queryKey: ['nextOccurrences', recurringId, count],
    queryFn: () => getNextOccurrences(recurringId, count),
    enabled: !!recurringId,
  });

  if (isLoading) {
    return (
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Calendar className="w-5 h-5" />
            Next {count} Occurrences
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="space-y-3">
            {[1, 2, 3].map((i) => (
              <Skeleton key={i} className="h-12 w-full" />
            ))}
          </div>
        </CardContent>
      </Card>
    );
  }

  if (error || !occurrences || occurrences.length === 0) {
    return null;
  }

  const now = new Date();
  const upcoming = occurrences.filter(o => !o.is_past);
  const past = occurrences.filter(o => o.is_past);

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Calendar className="w-5 h-5" />
          Next {count} Occurrences
        </CardTitle>
      </CardHeader>
      <CardContent>
        <div className="space-y-3">
          {upcoming.map((occurrence, index) => {
            const date = new Date(occurrence.date);
            const daysUntil = Math.ceil((date.getTime() - now.getTime()) / (1000 * 60 * 60 * 24));
            
            return (
              <div
                key={`${occurrence.recurring_id}-${index}`}
                className="flex items-center justify-between p-3 rounded-lg border bg-card hover:bg-accent/50 transition-colors"
              >
                <div className="flex items-center gap-3 flex-1">
                  <div className="p-2 rounded-full bg-muted">
                    {occurrence.amount > 0 ? (
                      <TrendingUp className="w-4 h-4 text-emerald-600 dark:text-emerald-400" />
                    ) : (
                      <TrendingDown className="w-4 h-4 text-red-600 dark:text-red-400" />
                    )}
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-medium truncate">
                      {occurrence.description}
                    </p>
                    <div className="flex items-center gap-2 mt-1">
                      <Badge variant={daysUntil <= 7 ? 'destructive' : 'secondary'} className="text-xs">
                        {daysUntil === 0 ? 'Today' : daysUntil === 1 ? 'Tomorrow' : `In ${daysUntil} days`}
                      </Badge>
                      <span className="text-xs text-muted-foreground">
                        {formatDate(occurrence.date)}
                      </span>
                    </div>
                  </div>
                </div>
                <div className="text-right ml-4">
                  <p className={`text-sm font-semibold ${
                    occurrence.amount > 0
                      ? 'text-emerald-600 dark:text-emerald-400'
                      : 'text-red-600 dark:text-red-400'
                  }`}>
                    {formatCurrency(Math.abs(occurrence.amount))}
                  </p>
                </div>
              </div>
            );
          })}
          {past.length > 0 && (
            <div className="pt-3 border-t">
              <p className="text-xs text-muted-foreground mb-2">Past occurrences:</p>
              {past.slice(0, 3).map((occurrence, index) => (
                <div
                  key={`past-${occurrence.recurring_id}-${index}`}
                  className="flex items-center justify-between p-2 rounded text-xs text-muted-foreground opacity-60"
                >
                  <span>{formatDate(occurrence.date)}</span>
                  <span>{formatCurrency(Math.abs(occurrence.amount))}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </CardContent>
    </Card>
  );
};

