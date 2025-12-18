import { cn } from "@/lib/utils";
import { cva, type VariantProps } from "class-variance-authority";

const skeletonVariants = cva(
  "rounded-md overflow-hidden relative",
  {
    variants: {
      variant: {
        default: "bg-muted",
        card: "bg-muted/50",
        text: "bg-muted rounded-sm",
        circle: "rounded-full",
        image: "bg-muted/30",
        shimmer: "bg-gradient-to-r from-muted via-muted/50 to-muted",
      },
      size: {
        default: "h-4 w-full",
        sm: "h-3 w-full",
        lg: "h-5 w-full",
        xl: "h-6 w-full",
        avatar: "h-10 w-10",
        icon: "h-6 w-6",
        thumbnail: "h-16 w-16",
        full: "h-full w-full",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  }
);

interface SkeletonProps
  extends React.HTMLAttributes<HTMLDivElement>,
    VariantProps<typeof skeletonVariants> {
  children?: React.ReactNode;
  showPulse?: boolean;
}

function Skeleton({
  className,
  variant,
  size,
  showPulse = true,
  children,
  ...props
}: SkeletonProps) {
  const baseClasses = cn(
    skeletonVariants({ variant, size }),
    showPulse && "animate-pulse",
    "relative overflow-hidden",
    className
  );

  if (children) {
    return (
      <div className={cn("relative", className)} {...props}>
        <div className="absolute inset-0 z-10">
          <div className={cn(skeletonVariants({ variant: "shimmer", size: "full" }), "animate-shimmer")} />
        </div>
        <div className="opacity-0">{children}</div>
      </div>
    );
  }

  return (
    <div className={baseClasses} {...props}>
      {variant === "shimmer" && (
        <div className="absolute inset-0 bg-gradient-to-r from-transparent via-white/10 to-transparent animate-shimmer" />
      )}
    </div>
  );
}

// Predefined skeleton components for common use cases
function CardSkeleton({ className }: { className?: string }) {
  return (
    <div className={cn("rounded-lg border bg-card p-6 space-y-4", className)}>
      <div className="flex items-center space-x-4">
        <Skeleton variant="circle" size="avatar" />
        <div className="space-y-2 flex-1">
          <Skeleton size="default" className="w-3/4" />
          <Skeleton size="sm" className="w-1/2" />
        </div>
      </div>
      <div className="space-y-2">
        <Skeleton size="sm" className="w-full" />
        <Skeleton size="sm" className="w-5/6" />
      </div>
    </div>
  );
}

function TableSkeleton({ rows = 5, columns = 4, className }: { rows?: number; columns?: number; className?: string }) {
  return (
    <div className={cn("space-y-3", className)}>
      <div className="flex gap-4 pb-2 border-b">
        {Array.from({ length: columns }).map((_, i) => (
          <Skeleton key={`header-${i}`} size="sm" className={cn("h-4", i === 0 ? "w-24" : i === columns - 1 ? "w-20" : "w-32")} />
        ))}
      </div>
      {Array.from({ length: rows }).map((_, rowIndex) => (
        <div key={`row-${rowIndex}`} className="flex gap-4 py-2">
          {Array.from({ length: columns }).map((_, colIndex) => (
            <Skeleton
              key={`cell-${rowIndex}-${colIndex}`}
              size="sm"
              className={cn(
                "h-4",
                colIndex === 0 ? "w-24" : colIndex === columns - 1 ? "w-20" : "w-32"
              )}
            />
          ))}
        </div>
      ))}
    </div>
  );
}

function DashboardCardSkeleton({ className }: { className?: string }) {
  return (
    <div className={cn("rounded-lg border bg-card p-6", className)}>
      <div className="flex items-center justify-between mb-4">
        <Skeleton variant="circle" size="icon" />
        <Skeleton size="sm" className="w-16 h-6" />
      </div>
      <Skeleton size="lg" className="w-3/4 mb-2" />
      <Skeleton size="sm" className="w-1/2" />
    </div>
  );
}

function TransactionSkeleton({ className }: { className?: string }) {
  return (
    <div className={cn("flex items-center justify-between py-3 px-2 rounded-lg", className)}>
      <div className="flex items-center gap-3 flex-1">
        <Skeleton variant="circle" size="avatar" />
        <div className="flex-1 space-y-1">
          <Skeleton size="sm" className="w-3/4" />
          <Skeleton size="sm" className="w-1/3" />
        </div>
      </div>
      <Skeleton size="sm" className="w-20 h-5" />
    </div>
  );
}

export {
  Skeleton,
  CardSkeleton,
  TableSkeleton,
  DashboardCardSkeleton,
  TransactionSkeleton,
  skeletonVariants
};
