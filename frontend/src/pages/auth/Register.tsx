import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Checkbox } from "@/components/ui/checkbox";
import { useToast } from "@/hooks/use-toast";
import { useAuthStore } from "@/store/useAuthStore";
import { useTranslation } from "@/i18n";

export default function Register() {
  const navigate = useNavigate();
  const { toast } = useToast();
  const { register } = useAuthStore();
  const { t } = useTranslation();
  const [searchParams] = useSearchParams();
  const selectedPlan = searchParams.get("plan") || "free";
  const [formData, setFormData] = useState({
    firstName: "",
    lastName: "",
    phone: "",
    email: "",
    password: "",
    confirmPassword: "",
    agreed: false,
  });
  const [isLoading, setIsLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (formData.password !== formData.confirmPassword) {
      toast({
        title: t("auth.register.errorTitle"),
        description: t("auth.register.passwordMismatch"),
        variant: "destructive",
      });
      return;
    }

    if (!formData.agreed) {
      toast({
        title: t("auth.register.errorTitle"),
        description: t("auth.register.termsRequired"),
        variant: "destructive",
      });
      return;
    }

    setIsLoading(true);

    try {
      const apiFormData = new FormData();
      apiFormData.append("first_name", formData.firstName);
      apiFormData.append("last_name", formData.lastName);
      apiFormData.append("email", formData.email);
      apiFormData.append("password", formData.password);
      apiFormData.append("currency", "VND");
      apiFormData.append("timezone", "Asia/Ho_Chi_Minh");
      apiFormData.append("notifications_enabled", "true");
      apiFormData.append("subscription_tier", selectedPlan);

      await register(apiFormData);

      toast({
        title: t("auth.register.successTitle"),
        description: t("auth.register.successDesc"),
      });

      navigate("/auth/login");
    } catch (error) {
      toast({
        title: t("auth.register.errorTitle"),
        description:
          error instanceof Error
            ? error.message
            : t("common.error"),
        variant: "destructive",
      });
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div>
      <div className="text-center mb-6">
        <h2 className="text-2xl font-bold text-foreground">{t("auth.register.title")}</h2>
        <p className="text-sm text-muted-foreground mt-1">
          {t("auth.register.subtitle")}
        </p>
        {selectedPlan !== "free" && (
          <div className="mt-4 space-y-1">
            <div className="inline-flex items-center gap-2 rounded-full border border-primary/40 bg-primary/5 px-3 py-1 text-[11px] text-primary">
              <span className="font-semibold">
                {selectedPlan === "pro" ? "Gói Pro" : "Gói Business"}
              </span>
              <span className="h-1 w-1 rounded-full bg-primary/50" />
              <span className="text-primary/80">
                Có thể nâng cấp / hạ cấp
              </span>
            </div>
            <p className="text-[11px] text-muted-foreground">
              Toàn bộ gói có thể thay đổi trong phần cài đặt sau khi đăng ký.
            </p>
          </div>
        )}
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="grid grid-cols-2 gap-4">
          <div className="space-y-2">
            <Label htmlFor="firstName">{t("auth.register.firstName")}</Label>
            <Input
              id="firstName"
              placeholder="Văn A"
              value={formData.firstName}
              onChange={(e) =>
                setFormData({ ...formData, firstName: e.target.value })
              }
              required
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="lastName">{t("auth.register.lastName")}</Label>
            <Input
              id="lastName"
              placeholder="Nguyễn"
              value={formData.lastName}
              onChange={(e) =>
                setFormData({ ...formData, lastName: e.target.value })
              }
              required
            />
          </div>
        </div>

        <div className="space-y-2">
          <Label htmlFor="email">{t("auth.register.email")}</Label>
          <Input
            id="email"
            type="email"
            placeholder="email@example.com"
            value={formData.email}
            onChange={(e) =>
              setFormData({ ...formData, email: e.target.value })
            }
            required
          />
        </div>

        <div className="space-y-2">
          <Label htmlFor="phone">{t("auth.register.phone")}</Label>
          <Input
            id="phone"
            type="tel"
            placeholder="0912345678"
            value={formData.phone}
            onChange={(e) =>
              setFormData({ ...formData, phone: e.target.value })
            }
            required
          />
        </div>

        <div className="space-y-2">
          <Label htmlFor="password">{t("auth.register.password")}</Label>
          <Input
            id="password"
            type="password"
            placeholder="••••••••"
            value={formData.password}
            onChange={(e) =>
              setFormData({ ...formData, password: e.target.value })
            }
            required
          />
        </div>

        <div className="space-y-2">
          <Label htmlFor="confirmPassword">{t("auth.register.confirmPassword")}</Label>
          <Input
            id="confirmPassword"
            type="password"
            placeholder="••••••••"
            value={formData.confirmPassword}
            onChange={(e) =>
              setFormData({ ...formData, confirmPassword: e.target.value })
            }
            required
          />
        </div>

        <div className="flex items-start space-x-2">
          <Checkbox
            id="terms"
            checked={formData.agreed}
            onCheckedChange={(checked) =>
              setFormData({ ...formData, agreed: checked as boolean })
            }
          />
          <label
            htmlFor="terms"
            className="text-sm text-muted-foreground leading-tight"
          >
            {t("auth.register.termsAgree")}{" "}
            <button type="button" className="text-primary hover:underline">
              {t("auth.register.termsOfService")}
            </button>{" "}
            {t("auth.register.and")}{" "}
            <button type="button" className="text-primary hover:underline">
              {t("auth.register.privacyPolicy")}
            </button>
          </label>
        </div>

        <Button
          type="submit"
          className="w-full bg-gradient-primary"
          disabled={isLoading}
        >
          {isLoading ? t("auth.register.loading") : t("auth.register.submit")}
        </Button>
      </form>

      <div className="mt-6 text-center text-sm">
        <span className="text-muted-foreground">{t("auth.register.hasAccount")} </span>
        <Link
          to="/auth/login"
          className="text-primary font-medium hover:underline"
        >
          {t("auth.register.signIn")}
        </Link>
      </div>
    </div>
  );
}
