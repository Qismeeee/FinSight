import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { Eye, EyeOff, Search, Calendar } from "lucide-react";

import { cn } from "@/lib/utils";

const inputVariants = cva(
  "flex w-full rounded-md border bg-background px-3 py-2 text-base ring-offset-background file:border-0 file:bg-transparent file:text-sm file:font-medium placeholder:text-muted-foreground transition-all duration-200 focus-visible:outline-none disabled:cursor-not-allowed disabled:opacity-50 md:text-sm",
  {
    variants: {
      variant: {
        default: "border-input hover:border-primary/50 focus-visible:border-primary focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2",
        success: "border-success hover:border-success/70 focus-visible:border-success focus-visible:ring-2 focus-visible:ring-success/20 focus-visible:ring-offset-2",
        error: "border-destructive hover:border-destructive/70 focus-visible:border-destructive focus-visible:ring-2 focus-visible:ring-destructive/20 focus-visible:ring-offset-2",
        warning: "border-warning hover:border-warning/70 focus-visible:border-warning focus-visible:ring-2 focus-visible:ring-warning/20 focus-visible:ring-offset-2",
        ghost: "border-transparent bg-transparent hover:bg-accent hover:border-accent focus-visible:bg-accent focus-visible:border-accent focus-visible:ring-1 focus-visible:ring-ring",
      },
      size: {
        default: "h-10",
        sm: "h-9 text-xs",
        lg: "h-12 text-base",
        xl: "h-14 text-lg",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  }
);

interface InputProps
  extends React.InputHTMLAttributes<HTMLInputElement>,
    VariantProps<typeof inputVariants> {
  label?: string;
  helperText?: string;
  errorText?: string;
  successText?: string;
  warningText?: string;
  leftIcon?: React.ReactNode;
  rightIcon?: React.ReactNode;
  loading?: boolean;
  onClear?: () => void;
}

const Input = React.forwardRef<HTMLInputElement, InputProps>(
  ({
    className,
    variant,
    size,
    type,
    label,
    helperText,
    errorText,
    successText,
    warningText,
    leftIcon,
    rightIcon,
    loading,
    onClear,
    disabled,
    value,
    ...props
  }, ref) => {
    const [showPassword, setShowPassword] = React.useState(false);
    const [isFocused, setIsFocused] = React.useState(false);

    const inputType = type === "password" && showPassword ? "text" : type;
    const hasValue = value !== undefined && value !== "";

    // Determine variant based on state
    const currentVariant = errorText ? "error" :
                          successText ? "success" :
                          warningText ? "warning" : variant;

    const renderLeftIcon = () => {
      if (type === "search") return <Search className="h-4 w-4 text-muted-foreground" />;
      if (type === "date") return <Calendar className="h-4 w-4 text-muted-foreground" />;
      return leftIcon;
    };

    const renderRightIcon = () => {
      if (loading) return null; // Loading handled separately
      if (type === "password") {
        return (
          <button
            type="button"
            onClick={() => setShowPassword(!showPassword)}
            className="text-muted-foreground hover:text-foreground transition-colors"
            tabIndex={-1}
          >
            {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
          </button>
        );
      }
      if (hasValue && onClear) {
        return (
          <button
            type="button"
            onClick={onClear}
            className="text-muted-foreground hover:text-foreground transition-colors"
            tabIndex={-1}
          >
            ×
          </button>
        );
      }
      return rightIcon;
    };

    return (
      <div className="space-y-2 w-full">
        {label && (
          <label className={cn(
            "text-sm font-medium leading-none peer-disabled:cursor-not-allowed peer-disabled:opacity-70",
            currentVariant === "error" && "text-destructive",
            currentVariant === "success" && "text-success",
            currentVariant === "warning" && "text-warning"
          )}>
            {label}
          </label>
        )}

        <div className="relative">
          {renderLeftIcon() && (
            <div className="absolute left-3 top-1/2 transform -translate-y-1/2 text-muted-foreground">
              {renderLeftIcon()}
            </div>
          )}

          <input
            type={inputType}
            className={cn(
              inputVariants({ variant: currentVariant, size }),
              renderLeftIcon() && "pl-10",
              (renderRightIcon() || loading) && "pr-10",
              "vietnamese-text",
              className
            )}
            ref={ref}
            disabled={disabled || loading}
            value={value}
            onFocus={(e) => {
              setIsFocused(true);
              props.onFocus?.(e);
            }}
            onBlur={(e) => {
              setIsFocused(false);
              props.onBlur?.(e);
            }}
            {...props}
          />

          {(renderRightIcon() || loading) && (
            <div className="absolute right-3 top-1/2 transform -translate-y-1/2">
              {loading && (
                <div className="animate-spin h-4 w-4 border-2 border-primary border-t-transparent rounded-full" />
              )}
              {!loading && renderRightIcon()}
            </div>
          )}

          {/* Focus indicator */}
          {isFocused && (
            <div className="absolute inset-0 rounded-md border-2 border-primary/20 pointer-events-none" />
          )}
        </div>

        {/* Helper text */}
        {(helperText || errorText || successText || warningText) && (
          <div className="text-xs">
            {errorText && (
              <p className="text-destructive flex items-center gap-1">
                <span className="w-1 h-1 bg-destructive rounded-full" />
                {errorText}
              </p>
            )}
            {successText && (
              <p className="text-success flex items-center gap-1">
                <span className="w-1 h-1 bg-success rounded-full" />
                {successText}
              </p>
            )}
            {warningText && (
              <p className="text-warning flex items-center gap-1">
                <span className="w-1 h-1 bg-warning rounded-full" />
                {warningText}
              </p>
            )}
            {helperText && !errorText && !successText && !warningText && (
              <p className="text-muted-foreground">{helperText}</p>
            )}
          </div>
        )}
      </div>
    );
  }
);
Input.displayName = "Input";

export { Input, inputVariants };
