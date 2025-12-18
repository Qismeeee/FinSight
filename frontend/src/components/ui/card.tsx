import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";

import { cn } from "@/lib/utils";
import { Skeleton } from "./skeleton";

const cardVariants = cva(
  "rounded-lg border bg-card text-card-foreground transition-all duration-200 relative overflow-hidden group",
  {
    variants: {
      variant: {
        default: "shadow-card hover:shadow-lg hover:-translate-y-1 border-border",
        elevated: "shadow-lg hover:shadow-xl hover:-translate-y-2 border-border/50",
        glass: "glass-card backdrop-blur-sm bg-white/80 dark:bg-card/80 border-white/20 dark:border-border/50",
        outline: "border-2 border-border hover:border-primary/50 shadow-sm hover:shadow-md",
        flat: "border-0 shadow-sm hover:shadow-md",
        interactive: "shadow-md hover:shadow-lg hover:-translate-y-1 hover:border-primary/20 cursor-pointer border-border",
      },
      size: {
        default: "p-6",
        sm: "p-4",
        lg: "p-8",
        xl: "p-10",
        none: "",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  }
);

interface CardProps
  extends React.HTMLAttributes<HTMLDivElement>,
    VariantProps<typeof cardVariants> {
  interactive?: boolean;
}

const Card = React.forwardRef<HTMLDivElement, CardProps>(
  ({ className, variant, size, interactive, children, ...props }, ref) => {
    const cardVariant = interactive ? "interactive" : variant;

    return (
      <div
        ref={ref}
        className={cn(cardVariants({ variant: cardVariant, size, className }))}
        {...props}
      >
        {/* Subtle gradient overlay for interactive cards */}
        {interactive && (
          <div className="absolute inset-0 bg-gradient-to-br from-primary/5 via-transparent to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-300" />
        )}
        {children}
      </div>
    );
  }
);
Card.displayName = "Card";

const CardHeader = React.forwardRef<HTMLDivElement, React.HTMLAttributes<HTMLDivElement>>(
  ({ className, ...props }, ref) => (
    <div ref={ref} className={cn("flex flex-col space-y-1.5 p-6", className)} {...props} />
  ),
);
CardHeader.displayName = "CardHeader";

const CardTitle = React.forwardRef<HTMLParagraphElement, React.HTMLAttributes<HTMLHeadingElement>>(
  ({ className, ...props }, ref) => (
    <h3
      ref={ref}
      className={cn(
        "text-xl font-semibold leading-none tracking-tight text-foreground",
        "vietnamese-text",
        className
      )}
      {...props}
    />
  ),
);
CardTitle.displayName = "CardTitle";

const CardDescription = React.forwardRef<HTMLParagraphElement, React.HTMLAttributes<HTMLParagraphElement>>(
  ({ className, ...props }, ref) => (
    <p
      ref={ref}
      className={cn(
        "text-sm text-muted-foreground leading-relaxed",
        "vietnamese-text",
        className
      )}
      {...props}
    />
  ),
);
CardDescription.displayName = "CardDescription";

const CardContent = React.forwardRef<HTMLDivElement, React.HTMLAttributes<HTMLDivElement>>(
  ({ className, ...props }, ref) => (
    <div ref={ref} className={cn("p-6 pt-0 space-y-4", className)} {...props} />
  ),
);
CardContent.displayName = "CardContent";

const CardFooter = React.forwardRef<HTMLDivElement, React.HTMLAttributes<HTMLDivElement>>(
  ({ className, ...props }, ref) => (
    <div ref={ref} className={cn("flex items-center justify-between p-6 pt-0", className)} {...props} />
  ),
);
CardFooter.displayName = "CardFooter";

// Additional card components for specific use cases
interface StatCardProps extends React.HTMLAttributes<HTMLDivElement> {
  title: string;
  value: string | number;
  change?: {
    value: string;
    type: "increase" | "decrease" | "neutral";
  };
  icon?: React.ReactNode;
  loading?: boolean;
}

const StatCard = React.forwardRef<HTMLDivElement, StatCardProps>(
  ({ className, title, value, change, icon, loading = false, children, ...props }, ref) => {
    if (loading) {
      return (
        <Card ref={ref} className={cn("h-32", className)} {...props}>
          <CardContent className="flex items-center justify-between">
            <div className="flex-1 space-y-2">
              <Skeleton size="sm" className="w-20" />
              <Skeleton size="lg" className="w-32" />
            </div>
            <Skeleton variant="circle" size="icon" />
          </CardContent>
        </Card>
      );
    }

    return (
      <Card ref={ref} variant="elevated" className={cn("h-32", className)} {...props}>
        <CardContent className="flex items-center justify-between h-full">
          <div className="flex-1 space-y-1">
            <p className="text-sm font-medium text-muted-foreground">{title}</p>
            <p className="text-2xl font-bold text-foreground financial-text">{value}</p>
            {change && (
              <div className={cn(
                "text-sm font-medium flex items-center gap-1",
                change.type === "increase" && "text-success",
                change.type === "decrease" && "text-destructive",
                change.type === "neutral" && "text-muted-foreground"
              )}>
                {change.type === "increase" && "↑"}
                {change.type === "decrease" && "↓"}
                {change.value}
              </div>
            )}
          </div>
          <div className="w-12 h-12 rounded-lg bg-primary/10 flex items-center justify-center text-primary">
            {icon}
          </div>
        </CardContent>
      </Card>
    );
  }
);
StatCard.displayName = "StatCard";

export {
  Card,
  CardHeader,
  CardFooter,
  CardTitle,
  CardDescription,
  CardContent,
  StatCard,
  cardVariants
};
