import { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Check, ChevronDown, Sparkles, Bot } from 'lucide-react';
import { cn } from '@/lib/utils';

export interface AIModel {
  id: string;
  label: string;
  description: string;
  badge?: string;
  color?: string;
}

interface ModelSelectorProps {
  models: AIModel[];
  selectedModelId: string;
  onSelectModel: (modelId: string) => void;
  className?: string;
}

export function ModelSelector({
  models,
  selectedModelId,
  onSelectModel,
  className,
}: ModelSelectorProps) {
  const [isOpen, setIsOpen] = useState(false);
  const selectedModel = models.find((m) => m.id === selectedModelId);

  const handleSelect = (modelId: string) => {
    onSelectModel(modelId);
    setIsOpen(false);
  };

  return (
    <div className={cn('relative', className)}>
      {/* Trigger Button */}
      <button
        onClick={() => setIsOpen(!isOpen)}
        className={cn(
          'flex items-center gap-3 px-4 py-2.5 rounded-xl',
          'bg-background/80 dark:bg-background/60',
          'border border-border/60',
          'hover:border-primary/40',
          'transition-all duration-200',
          'shadow-sm hover:shadow-md',
          'backdrop-blur-lg',
          'focus:outline-none focus:ring-2 focus:ring-primary/20 focus:ring-offset-0',
          'min-w-[240px]',
          isOpen && 'border-primary/50 shadow-md ring-2 ring-primary/10'
        )}
        aria-expanded={isOpen}
        aria-haspopup="listbox"
      >
        <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-primary to-primary/80 flex items-center justify-center shadow-sm">
          <Bot className="w-4 h-4 text-white" />
        </div>

        <div className="flex-1 text-left min-w-0">
          <div className="flex items-center gap-2">
            <span className="font-semibold text-sm text-foreground truncate">
              {selectedModel?.label}
            </span>
            {selectedModel?.badge && (
              <span className="px-1.5 py-0.5 text-[10px] font-bold rounded-md bg-primary/10 text-primary">
                {selectedModel.badge}
              </span>
            )}
          </div>
          <p className="text-xs text-muted-foreground truncate">
            {selectedModel?.description}
          </p>
        </div>

        <ChevronDown
          className={cn(
            'w-4 h-4 text-muted-foreground flex-shrink-0 transition-transform duration-200',
            isOpen && 'rotate-180'
          )}
        />
      </button>

      {/* Dropdown Menu */}
      <AnimatePresence>
        {isOpen && (
          <>
            {/* Backdrop */}
            <div
              className="fixed inset-0 z-40"
              onClick={() => setIsOpen(false)}
              aria-hidden="true"
            />

            {/* Dropdown Content */}
            <motion.div
              initial={{ opacity: 0, y: -8, scale: 0.96 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: -8, scale: 0.96 }}
              transition={{ duration: 0.15, ease: 'easeOut' }}
              className={cn(
                'absolute top-full left-0 right-0 mt-2 z-50',
                'bg-background/95 dark:bg-background/90',
                'border border-border/60',
                'rounded-xl shadow-xl',
                'overflow-hidden',
                'backdrop-blur-xl'
              )}
              role="listbox"
            >
              <div className="p-1.5 max-h-[300px] overflow-y-auto chat-scrollbar">
                {models.map((model, index) => {
                  const isSelected = model.id === selectedModelId;

                  return (
                    <motion.button
                      key={model.id}
                      initial={{ opacity: 0, x: -8 }}
                      animate={{ opacity: 1, x: 0 }}
                      transition={{ delay: index * 0.03 }}
                      onClick={() => handleSelect(model.id)}
                      className={cn(
                        'w-full flex items-start gap-3 px-3 py-2.5 rounded-lg',
                        'text-left transition-all duration-150',
                        'hover:bg-muted/60 dark:hover:bg-muted/40',
                        isSelected && 'bg-primary/8 dark:bg-primary/15',
                        'focus:outline-none focus:ring-2 focus:ring-primary/20 focus:ring-inset'
                      )}
                      role="option"
                      aria-selected={isSelected}
                    >
                      {/* Selection Indicator */}
                      <div className="w-5 h-5 mt-0.5 flex items-center justify-center flex-shrink-0">
                        {isSelected && (
                          <motion.div
                            initial={{ scale: 0 }}
                            animate={{ scale: 1 }}
                            transition={{ type: 'spring', duration: 0.25 }}
                          >
                            <Check className="w-4 h-4 text-primary" />
                          </motion.div>
                        )}
                      </div>

                      {/* Model Info */}
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-2 mb-0.5">
                          <span
                            className={cn(
                              'font-semibold text-sm',
                              isSelected ? 'text-primary' : 'text-foreground'
                            )}
                          >
                            {model.label}
                          </span>
                          {model.badge && (
                            <span className="px-1.5 py-0.5 text-[10px] font-bold rounded-md bg-primary/10 text-primary">
                              {model.badge}
                            </span>
                          )}
                        </div>
                        <p
                          className={cn(
                            'text-xs',
                            isSelected ? 'text-primary/80' : 'text-muted-foreground'
                          )}
                        >
                          {model.description}
                        </p>
                      </div>
                    </motion.button>
                  );
                })}
              </div>

              {/* Footer Hint */}
              <div className="px-3 py-2.5 bg-muted/30 dark:bg-muted/20 border-t border-border/50">
                <p className="text-[11px] text-muted-foreground flex items-center gap-1.5 font-medium">
                  <Sparkles className="w-3 h-3 text-primary" />
                  Chọn mô hình AI phù hợp với nhu cầu của bạn
                </p>
              </div>
            </motion.div>
          </>
        )}
      </AnimatePresence>
    </div>
  );
}
