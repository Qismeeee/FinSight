import { cn } from "@/lib/utils";

interface PageContainerProps {
  children: React.ReactNode;
  title?: string;
  description?: string;
  action?: React.ReactNode;
  className?: string;
}

export function PageContainer({
  children,
  title,
  description,
  action,
  className,
}: PageContainerProps) {
  return (
    <div className={cn("flex flex-col h-full", className)}>
      {(title || description || action) && (
        <div className="px-4 py-4 sm:px-6 sm:py-6 border-b border-border bg-card/50">
          <div className="flex items-start justify-between gap-4">
            <div>
              {title && (
                <h1 className="text-xl sm:text-2xl font-bold text-foreground">
                  {title}
                </h1>
              )}
              {description && (
                <p className="text-sm text-muted-foreground mt-1">
                  {description}
                </p>
              )}
            </div>
            {action && <div className="flex-shrink-0">{action}</div>}
          </div>
        </div>
      )}
      <div className="flex-1 overflow-auto p-4 sm:p-6">
        {children}
      </div>
    </div>
  );
}
