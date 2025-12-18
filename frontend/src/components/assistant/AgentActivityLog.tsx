import { motion, AnimatePresence } from 'framer-motion';
import { 
  Wallet, 
  GraduationCap, 
  BarChart3, 
  TrendingUp, 
  Shield, 
  Brain,
  CheckCircle2,
  Loader2,
  AlertCircle,
  Clock
} from 'lucide-react';
import { cn } from '@/lib/utils';
import { AgentActivity } from '@/types';

interface AgentActivityLogProps {
  activities: AgentActivity[];
  isLoading?: boolean;
  className?: string;
}

const AGENT_CONFIG: Record<string, { 
  icon: typeof Wallet; 
  label: string; 
  color: string;
  bgColor: string;
}> = {
  budget: { 
    icon: Wallet, 
    label: 'Budget Agent', 
    color: 'text-emerald-600 dark:text-emerald-400',
    bgColor: 'bg-emerald-100 dark:bg-emerald-900/40'
  },
  education: { 
    icon: GraduationCap, 
    label: 'Education Agent', 
    color: 'text-blue-600 dark:text-blue-400',
    bgColor: 'bg-blue-100 dark:bg-blue-900/40'
  },
  report: { 
    icon: BarChart3, 
    label: 'Report Agent', 
    color: 'text-purple-600 dark:text-purple-400',
    bgColor: 'bg-purple-100 dark:bg-purple-900/40'
  },
  market_data: { 
    icon: TrendingUp, 
    label: 'Market Agent', 
    color: 'text-orange-600 dark:text-orange-400',
    bgColor: 'bg-orange-100 dark:bg-orange-900/40'
  },
  guardian: { 
    icon: Shield, 
    label: 'Guardian Agent', 
    color: 'text-red-600 dark:text-red-400',
    bgColor: 'bg-red-100 dark:bg-red-900/40'
  },
  orchestrator: { 
    icon: Brain, 
    label: 'Orchestrator', 
    color: 'text-indigo-600 dark:text-indigo-400',
    bgColor: 'bg-indigo-100 dark:bg-indigo-900/40'
  },
};

const STATUS_CONFIG: Record<string, { icon: typeof CheckCircle2; color: string }> = {
  completed: { icon: CheckCircle2, color: 'text-emerald-500' },
  processing: { icon: Loader2, color: 'text-blue-500' },
  thinking: { icon: Loader2, color: 'text-amber-500' },
  error: { icon: AlertCircle, color: 'text-red-500' },
};

export function AgentActivityLog({ activities, isLoading, className }: AgentActivityLogProps) {
  if (!activities?.length && !isLoading) return null;

  return (
    <motion.div
      initial={{ opacity: 0, height: 0 }}
      animate={{ opacity: 1, height: 'auto' }}
      exit={{ opacity: 0, height: 0 }}
      className={cn(
        'rounded-xl border border-border/50 bg-muted/30 backdrop-blur-sm',
        'overflow-hidden',
        className
      )}
    >
      <div className="px-3 py-2 border-b border-border/30 flex items-center gap-2">
        <Brain className="w-3.5 h-3.5 text-primary" />
        <span className="text-xs font-semibold text-foreground">
          Agent Activity
        </span>
        {isLoading && (
          <Loader2 className="w-3 h-3 text-primary animate-spin ml-auto" />
        )}
      </div>
      
      <div className="p-2 space-y-1.5">
        <AnimatePresence mode="popLayout">
          {activities.map((activity, index) => {
            const agentConfig = AGENT_CONFIG[activity.agent] || AGENT_CONFIG.orchestrator;
            const statusConfig = STATUS_CONFIG[activity.status] || STATUS_CONFIG.processing;
            const AgentIcon = agentConfig.icon;
            const StatusIcon = statusConfig.icon;

            return (
              <motion.div
                key={`${activity.agent}-${index}`}
                initial={{ opacity: 0, x: -10 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: 10 }}
                transition={{ delay: index * 0.05 }}
                className={cn(
                  'flex items-center gap-2.5 px-2.5 py-2 rounded-lg',
                  'transition-colors duration-200',
                  activity.status === 'completed' 
                    ? 'bg-background/50' 
                    : agentConfig.bgColor
                )}
              >
                {/* Agent Icon */}
                <div className={cn(
                  'flex-shrink-0 w-6 h-6 rounded-md flex items-center justify-center',
                  agentConfig.bgColor
                )}>
                  <AgentIcon className={cn('w-3.5 h-3.5', agentConfig.color)} />
                </div>

                {/* Description */}
                <div className="flex-1 min-w-0">
                  <p className={cn(
                    'text-xs font-medium truncate',
                    activity.status === 'error' 
                      ? 'text-red-600 dark:text-red-400' 
                      : 'text-foreground'
                  )}>
                    {activity.description}
                  </p>
                </div>

                {/* Duration & Status */}
                <div className="flex items-center gap-1.5 flex-shrink-0">
                  {activity.duration_ms && activity.status === 'completed' && (
                    <span className="text-[10px] text-muted-foreground flex items-center gap-0.5">
                      <Clock className="w-2.5 h-2.5" />
                      {activity.duration_ms < 1000 
                        ? `${activity.duration_ms}ms` 
                        : `${(activity.duration_ms / 1000).toFixed(1)}s`
                      }
                    </span>
                  )}
                  <StatusIcon 
                    className={cn(
                      'w-3.5 h-3.5',
                      statusConfig.color,
                      (activity.status === 'processing' || activity.status === 'thinking') && 'animate-spin'
                    )} 
                  />
                </div>
              </motion.div>
            );
          })}
        </AnimatePresence>

        {/* Loading placeholder */}
        {isLoading && activities.length === 0 && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            className="flex items-center gap-2.5 px-2.5 py-2 rounded-lg bg-primary/5"
          >
            <div className="w-6 h-6 rounded-md bg-primary/10 flex items-center justify-center">
              <Brain className="w-3.5 h-3.5 text-primary" />
            </div>
            <p className="text-xs font-medium text-muted-foreground">
              Đang phân tích yêu cầu...
            </p>
            <Loader2 className="w-3.5 h-3.5 text-primary animate-spin ml-auto" />
          </motion.div>
        )}
      </div>
    </motion.div>
  );
}

// Compact inline version for message bubble
export function AgentActivityBadges({ activities, className }: { activities?: AgentActivity[]; className?: string }) {
  if (!activities?.length) return null;

  return (
    <div className={cn('flex flex-wrap gap-1', className)}>
      {activities.map((activity, index) => {
        const agentConfig = AGENT_CONFIG[activity.agent] || AGENT_CONFIG.orchestrator;
        const AgentIcon = agentConfig.icon;

        return (
          <motion.span
            key={`${activity.agent}-${index}`}
            initial={{ scale: 0.8, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            transition={{ delay: index * 0.05 }}
            className={cn(
              'inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-[10px]',
              'border',
              activity.status === 'completed' 
                ? 'bg-emerald-50 dark:bg-emerald-950/30 border-emerald-200 dark:border-emerald-800 text-emerald-700 dark:text-emerald-300'
                : activity.status === 'error'
                ? 'bg-red-50 dark:bg-red-950/30 border-red-200 dark:border-red-800 text-red-700 dark:text-red-300'
                : 'bg-muted border-border text-muted-foreground'
            )}
            title={activity.description}
          >
            <AgentIcon className="w-2.5 h-2.5" />
            <span className="font-medium capitalize">{activity.agent.replace('_', ' ')}</span>
            {activity.duration_ms && (
              <span className="opacity-70">
                {activity.duration_ms < 1000 
                  ? `${activity.duration_ms}ms` 
                  : `${(activity.duration_ms / 1000).toFixed(1)}s`
                }
              </span>
            )}
          </motion.span>
        );
      })}
    </div>
  );
}

