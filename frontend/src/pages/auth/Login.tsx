import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent, CardHeader } from "@/components/ui/card";
import { Mail, Lock } from "lucide-react";
import { useAuthStore } from "@/store/useAuthStore";
import { useToast } from "@/hooks/use-toast";
import { useTranslation } from "@/i18n";

export default function Login() {
  const navigate = useNavigate();
  const { toast } = useToast();
  const { login } = useAuthStore();
  const { t } = useTranslation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [errors, setErrors] = useState<{
    email?: string;
    password?: string;
  }>({});

  const validateForm = () => {
    const newErrors: typeof errors = {};

    if (!email) {
      newErrors.email = t("errors.validationError");
    } else if (!/\S+@\S+\.\S+/.test(email)) {
      newErrors.email = t("errors.validationError");
    }

    if (!password) {
      newErrors.password = t("errors.validationError");
    } else if (password.length < 6) {
      newErrors.password = t("errors.validationError");
    }

    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (!validateForm()) {
      return;
    }

    setIsLoading(true);
    setErrors({});

    try {
      await login(email, password);

      toast({
        title: t("auth.login.successTitle"),
        description: t("auth.login.successDesc"),
      });

      navigate("/app/dashboard");
    } catch (error) {
      toast({
        title: t("auth.login.errorTitle"),
        description:
          error instanceof Error
            ? error.message
            : t("auth.login.errorDesc"),
        variant: "destructive",
      });
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <Card variant="elevated" className="w-full max-w-md mx-auto">
      <CardHeader>
        <div className="text-center mb-6">
          <h1 className="text-3xl font-bold vietnamese-headline text-foreground mb-2">
            {t("auth.login.title")}
          </h1>
          <p className="text-sm text-muted-foreground vietnamese-body">
            {t("auth.login.subtitle")}
          </p>
        </div>
      </CardHeader>

      <CardContent className="space-y-6">
        <form onSubmit={handleSubmit} className="space-y-5">
          <div className="space-y-3">
            <Input
              id="email"
              type="email"
              label={t("auth.login.email")}
              placeholder={t("auth.login.email").toLowerCase()}
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              errorText={errors.email}
              leftIcon={<Mail className="h-4 w-4" />}
              disabled={isLoading}
              autoComplete="email"
              aria-describedby="email-error"
              className="vietnamese-body"
            />
          </div>

          <div className="space-y-3">
            <Input
              id="password"
              type="password"
              label={t("auth.login.password")}
              placeholder={t("auth.login.password").toLowerCase()}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              errorText={errors.password}
              leftIcon={<Lock className="h-4 w-4" />}
              disabled={isLoading}
              autoComplete="current-password"
              aria-describedby="password-error"
              className="vietnamese-body"
            />
          </div>

          <div className="flex justify-between items-center text-sm">
            <Link
              to="/auth/forgot-password"
              className="text-primary hover:text-primary/80 transition-colors vietnamese-caption"
            >
              {t("auth.login.forgotPassword")}
            </Link>
          </div>

          <Button
            type="submit"
            variant="premium"
            size="lg"
            loading={isLoading}
            loadingText={t("auth.login.loading")}
            disabled={isLoading}
            className="w-full vietnamese-subtitle"
          >
            {isLoading ? "" : t("auth.login.submit")}
          </Button>
        </form>

        <div className="relative">
          <div className="absolute inset-0 flex items-center">
            <span className="w-full border-t" />
          </div>
          <div className="relative flex justify-center text-xs uppercase">
            <span className="bg-background px-2 text-muted-foreground">
              {t("common.back").toLowerCase() === "quay lại" ? "Hoặc" : "Or"}
            </span>
          </div>
        </div>

        <div className="text-center text-sm vietnamese-body">
          <span className="text-muted-foreground">{t("auth.login.noAccount")} </span>
          <Link
            to="/auth/register"
            className="text-primary font-medium hover:text-primary/80 transition-colors"
          >
            {t("auth.register.title")}
          </Link>
        </div>

        <div className="text-center">
          <Link
            to="/"
            className="text-xs text-muted-foreground hover:text-foreground transition-colors vietnamese-caption"
          >
            ← {t("common.back")} {t("nav.dashboard").toLowerCase() === "tổng quan" ? "trang chủ" : "home"}
          </Link>
        </div>
      </CardContent>
    </Card>
  );
}
