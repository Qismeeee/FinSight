import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Skeleton } from '@/components/ui/skeleton';
import { getCalendarView, CalendarEvent } from '@/services/recurringService';
import { formatCurrency, formatDate } from '@/utils/format';
import { Calendar as CalendarIcon, ChevronLeft, ChevronRight } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';

interface RecurringCalendarProps {
  startDate?: string;
  endDate?: string;
}

export const RecurringCalendar: React.FC<RecurringCalendarProps> = ({ 
  startDate: initialStartDate,
  endDate: initialEndDate 
}) => {
  const now = new Date();
  const [currentMonth, setCurrentMonth] = useState(now.getMonth());
  const [currentYear, setCurrentYear] = useState(now.getFullYear());

  const startOfMonth = new Date(currentYear, currentMonth, 1);
  const endOfMonth = new Date(currentYear, currentMonth + 1, 0);
  
  const startDate = initialStartDate || startOfMonth.toISOString().split('T')[0];
  const endDate = initialEndDate || endOfMonth.toISOString().split('T')[0];

  const { data: calendarEvents, isLoading, error } = useQuery<CalendarEvent[]>({
    queryKey: ['calendarView', startDate, endDate],
    queryFn: () => getCalendarView(startDate, endDate),
    enabled: !!startDate && !!endDate,
  });

  const navigateMonth = (direction: 'prev' | 'next') => {
    if (direction === 'prev') {
      if (currentMonth === 0) {
        setCurrentMonth(11);
        setCurrentYear(currentYear - 1);
      } else {
        setCurrentMonth(currentMonth - 1);
      }
    } else {
      if (currentMonth === 11) {
        setCurrentMonth(0);
        setCurrentYear(currentYear + 1);
      } else {
        setCurrentMonth(currentMonth + 1);
      }
    }
  };

  const eventsByDate = React.useMemo(() => {
    const map = new Map<string, CalendarEvent['events']>();
    calendarEvents?.forEach(event => {
      map.set(event.date, event.events);
    });
    return map;
  }, [calendarEvents]);

  const daysInMonth = new Date(currentYear, currentMonth + 1, 0).getDate();
  const firstDayOfMonth = new Date(currentYear, currentMonth, 1).getDay();
  const days = Array.from({ length: daysInMonth }, (_, i) => i + 1);

  if (isLoading) {
    return (
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <CalendarIcon className="w-5 h-5" />
            Calendar View
          </CardTitle>
        </CardHeader>
        <CardContent>
          <Skeleton className="h-96 w-full" />
        </CardContent>
      </Card>
    );
  }

  if (error) {
    return (
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <CalendarIcon className="w-5 h-5" />
            Calendar View
          </CardTitle>
        </CardHeader>
        <CardContent>
          <p className="text-sm text-muted-foreground">Failed to load calendar events</p>
        </CardContent>
      </Card>
    );
  }

  const monthNames = [
    'January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December'
  ];

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between">
          <CardTitle className="flex items-center gap-2">
            <CalendarIcon className="w-5 h-5" />
            Calendar View
          </CardTitle>
          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => navigateMonth('prev')}
            >
              <ChevronLeft className="w-4 h-4" />
            </Button>
            <span className="text-sm font-medium min-w-[120px] text-center">
              {monthNames[currentMonth]} {currentYear}
            </span>
            <Button
              variant="outline"
              size="sm"
              onClick={() => navigateMonth('next')}
            >
              <ChevronRight className="w-4 h-4" />
            </Button>
          </div>
        </div>
      </CardHeader>
      <CardContent>
        <div className="grid grid-cols-7 gap-1 mb-2">
          {['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'].map(day => (
            <div key={day} className="text-center text-xs font-medium text-muted-foreground p-2">
              {day}
            </div>
          ))}
        </div>
        <div className="grid grid-cols-7 gap-1">
          {Array.from({ length: firstDayOfMonth }).map((_, i) => (
            <div key={`empty-${i}`} className="aspect-square" />
          ))}
          {days.map(day => {
            const date = new Date(currentYear, currentMonth, day);
            const dateStr = date.toISOString().split('T')[0];
            const events = eventsByDate.get(dateStr) || [];
            
            return (
              <div
                key={day}
                className="aspect-square border rounded-lg p-1 hover:bg-accent transition-colors"
              >
                <div className="text-xs font-medium mb-1">{day}</div>
                <div className="space-y-0.5">
                  {events.slice(0, 2).map((event, idx) => (
                    <Badge
                      key={idx}
                      variant={event.type === 'goal' ? 'default' : 'secondary'}
                      className="text-[10px] px-1 py-0 w-full truncate"
                      title={event.description || event.name}
                    >
                      {event.type === 'goal' ? '🎯' : event.amount > 0 ? '↑' : '↓'} {formatCurrency(Math.abs(event.amount))}
                    </Badge>
                  ))}
                  {events.length > 2 && (
                    <div className="text-[10px] text-muted-foreground">
                      +{events.length - 2} more
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </CardContent>
    </Card>
  );
};

