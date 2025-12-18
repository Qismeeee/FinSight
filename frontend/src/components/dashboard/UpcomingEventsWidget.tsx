import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Skeleton } from '@/components/ui/skeleton';
import { getUpcomingEvents, UpcomingEvent } from '@/services/recurringService';
import { formatCurrency, formatDate } from '@/utils/format';
import { Calendar, TrendingDown, TrendingUp, Target, AlertCircle } from 'lucide-react';
import { Badge } from '@/components/ui/badge';

export const UpcomingEventsWidget: React.FC = () => {
  const { data: events, isLoading, error } = useQuery({
    queryKey: ['upcomingEvents', 30],
    queryFn: () => getUpcomingEvents(30),
    staleTime: 5 * 60 * 1000, // 5 minutes
  });

  if (isLoading) {
    return (
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Calendar className="w-5 h-5" />
            Upcoming Events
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

  if (error) {
    return (
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Calendar className="w-5 h-5" />
            Upcoming Events
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="flex items-center gap-2 text-amber-600 dark:text-amber-400">
            <AlertCircle className="w-4 h-4" />
            <span className="text-sm">Failed to load upcoming events</span>
          </div>
        </CardContent>
      </Card>
    );
  }

  const upcomingEvents = events?.slice(0, 5) || [];

  if (upcomingEvents.length === 0) {
    return (
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Calendar className="w-5 h-5" />
            Upcoming Events
          </CardTitle>
        </CardHeader>
        <CardContent>
          <p className="text-sm text-muted-foreground">No upcoming events in the next 30 days</p>
        </CardContent>
      </Card>
    );
  }

  const getEventIcon = (event: UpcomingEvent) => {
    if (event.type === 'goal') {
      return <Target className="w-4 h-4 text-blue-600 dark:text-blue-400" />;
    }
    return event.amount > 0 ? (
      <TrendingUp className="w-4 h-4 text-emerald-600 dark:text-emerald-400" />
    ) : (
      <TrendingDown className="w-4 h-4 text-red-600 dark:text-red-400" />
    );
  };

  const getDaysLabel = (days: number) => {
    if (days === 0) return 'Today';
    if (days === 1) return 'Tomorrow';
    return `In ${days} days`;
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Calendar className="w-5 h-5" />
          Upcoming Events
        </CardTitle>
      </CardHeader>
      <CardContent>
        <div className="space-y-3">
          {upcomingEvents.map((event, index) => (
            <div
              key={`${event.entity_id}-${index}`}
              className="flex items-center justify-between p-3 rounded-lg border bg-card hover:bg-accent/50 transition-colors"
            >
              <div className="flex items-center gap-3 flex-1">
                <div className="p-2 rounded-full bg-muted">
                  {getEventIcon(event)}
                </div>
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-medium truncate">
                    {event.description}
                  </p>
                  <div className="flex items-center gap-2 mt-1">
                    <Badge variant={event.days_until <= 3 ? 'destructive' : 'secondary'} className="text-xs">
                      {getDaysLabel(event.days_until)}
                    </Badge>
                    <span className="text-xs text-muted-foreground">
                      {formatDate(event.date)}
                    </span>
                  </div>
                </div>
              </div>
              <div className="text-right ml-4">
                <p className={`text-sm font-semibold ${
                  event.type === 'goal' 
                    ? 'text-blue-600 dark:text-blue-400'
                    : event.amount > 0
                    ? 'text-emerald-600 dark:text-emerald-400'
                    : 'text-red-600 dark:text-red-400'
                }`}>
                  {formatCurrency(Math.abs(event.amount))}
                </p>
                <p className="text-xs text-muted-foreground capitalize">
                  {event.type}
                </p>
              </div>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  );
};

