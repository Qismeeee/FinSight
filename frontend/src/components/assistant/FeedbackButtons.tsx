import { useState } from 'react';
import { Button } from '@/components/ui/button';
import { ThumbsUp, ThumbsDown } from 'lucide-react';
import { cn } from '@/lib/utils';

interface FeedbackButtonsProps {
  messageId: string;
  conversationId?: string;
  initialRating?: number;
  onRate: (rating: 'up' | 'down') => Promise<void>;
  disabled?: boolean;
}

export function FeedbackButtons({
  messageId,
  conversationId,
  initialRating,
  onRate,
  disabled,
}: FeedbackButtonsProps) {
  const [rating, setRating] = useState<'up' | 'down' | null>(() => {
    if (initialRating === 5) return 'up';
    if (initialRating === 1) return 'down';
    return null;
  });
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleRate = async (newRating: 'up' | 'down') => {
    if (rating === newRating || isSubmitting || disabled || !conversationId) return;

    setIsSubmitting(true);
    try {
      await onRate(newRating);
      setRating(newRating);
    } catch (error) {
      console.error('Failed to submit feedback:', error);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="flex items-center gap-1 mt-2">
      <Button
        size="sm"
        variant="ghost"
        className={cn(
          'h-7 w-7 p-0',
          rating === 'up' && 'text-green-600 bg-green-50 hover:bg-green-100'
        )}
        onClick={() => handleRate('up')}
        disabled={isSubmitting || disabled || !conversationId}
        title="Hữu ích"
      >
        <ThumbsUp className="h-4 w-4" />
      </Button>
      <Button
        size="sm"
        variant="ghost"
        className={cn(
          'h-7 w-7 p-0',
          rating === 'down' && 'text-red-600 bg-red-50 hover:bg-red-100'
        )}
        onClick={() => handleRate('down')}
        disabled={isSubmitting || disabled || !conversationId}
        title="Không hữu ích"
      >
        <ThumbsDown className="h-4 w-4" />
      </Button>
    </div>
  );
}
