import * as React from "react";
import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import { Loader2 } from "lucide-react";

import { cn } from "@/lib/utils";

const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-md text-sm font-medium ring-offset-background transition-all duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:pointer-events-none disabled:opacity-50 [&_svg]:pointer-events-none [&_svg]:size-4 [&_svg]:shrink-0 relative overflow-hidden group",
  {
    variants: {
      variant: {
        default: "bg-primary text-primary-foreground hover:bg-primary/90 hover:scale-[1.02] active:scale-[0.98] shadow-md hover:shadow-lg glow-primary-subtle hover:glow-primary",
        destructive: "bg-destructive text-destructive-foreground hover:bg-destructive/90 hover:scale-[1.02] active:scale-[0.98] shadow-md hover:shadow-lg",
        outline: "border-2 border-input bg-background hover:bg-accent hover:text-accent-foreground hover:border-accent hover:scale-[1.02] active:scale-[0.98] transition-colors",
        secondary: "bg-secondary text-secondary-foreground hover:bg-secondary/80 hover:scale-[1.02] active:scale-[0.98] shadow-sm hover:shadow-md",
        ghost: "hover:bg-accent hover:text-accent-foreground hover:scale-[1.02] active:scale-[0.98]",
        link: "text-primary underline-offset-4 hover:underline decoration-2 hover:decoration-primary/60",
        premium: "bg-gradient-primary text-primary-foreground hover:scale-[1.02] active:scale-[0.98] shadow-lg hover:shadow-xl hover:shadow-primary/25 border border-primary/20",
        success: "bg-success text-success-foreground hover:bg-success/90 hover:scale-[1.02] active:scale-[0.98] shadow-md hover:shadow-lg",
        warning: "bg-warning text-warning-foreground hover:bg-warning/90 hover:scale-[1.02] active:scale-[0.98] shadow-md hover:shadow-lg",
        glass: "bg-white/10 backdrop-blur-sm border border-white/20 text-foreground hover:bg-white/20 hover:scale-[1.02] active:scale-[0.98] shadow-lg",
      },
      size: {
        default: "h-10 px-4 py-2 text-sm",
        sm: "h-9 rounded-md px-3 text-xs",
        lg: "h-12 rounded-md px-8 text-base font-semibold",
        icon: "h-10 w-10",
        xl: "h-14 rounded-lg px-10 text-lg font-semibold",
      },
      loading: {
        true: "cursor-not-allowed opacity-90",
        false: "",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
      loading: false,
    },
  },
);

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {
  asChild?: boolean;
  loading?: boolean;
  loadingText?: string;
}

const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({
    className,
    variant,
    size,
    loading = false,
    loadingText,
    disabled,
    children,
    asChild = false,
    ...props
  }, ref) => {
    const [isLoading, setIsLoading] = React.useState(loading);

    // Sync external loading state with internal state
    React.useEffect(() => {
      setIsLoading(loading);
    }, [loading]);

    const Comp = asChild ? Slot : "button";

    const renderContent = () => {
      if (isLoading) {
        return (
          <>
            <Loader2 className="h-4 w-4 animate-spin" />
            <span>{loadingText || "Đang xử lý..."}</span>
          </>
        );
      }

      return children;
    };

    if (asChild) {
      return (
        <Comp
          className={cn(buttonVariants({ variant, size, loading: isLoading, className }))}
          ref={ref}
          {...props}
        >
          {renderContent()}
        </Comp>
      );
    }

    return (
      <button
        className={cn(buttonVariants({ variant, size, loading: isLoading, className }))}
        ref={ref}
        disabled={disabled || isLoading}
        aria-disabled={disabled || isLoading}
        aria-busy={isLoading}
        {...props}
      >
        {/* Ripple effect overlay */}
        <span className="absolute inset-0 rounded-md overflow-hidden">
          <span className="absolute inset-0 bg-white/20 opacity-0 group-hover:opacity-100 transition-opacity duration-300"
                style={{
                  background: 'radial-gradient(circle at var(--mouse-x, 50%) var(--mouse-y, 50%), rgba(255,255,255,0.2) 0%, transparent 70%)'
                }} />
        </span>
        {renderContent()}
      </button>
    );
  },
);
Button.displayName = "Button";

export { Button, buttonVariants };
