import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Input } from "@/components/ui/input";
import { Card } from "@/components/ui/card";
import { cn } from "@/lib/utils";
import { useToast } from "@/hooks/use-toast";
import { useTranslation } from "@/i18n";
import { API_BASE_URL, getAuthHeaders } from "@/utils/api";
import { Loader2, Globe, Wallet, Target, User } from "lucide-react";

interface OnboardingData {
  language_preference: string;
  timezone: string;
  monthly_income: number | null;
  financial_goals: string[];
  risk_tolerance: string;
  first_account_name: string;
}

export default function Onboarding() {
  const navigate = useNavigate();
  const { toast } = useToast();
  const { t, language, setLanguage } = useTranslation();
  const [step, setStep] = useState(1);
  const [isLoading, setIsLoading] = useState(false);
  
  const [formData, setFormData] = useState<OnboardingData>({
    language_preference: language,
    timezone: "Asia/Ho_Chi_Minh",
    monthly_income: null,
    financial_goals: [],
    risk_tolerance: "moderate",
    first_account_name: "",
  });

  const goals = [
    { id: "save", label: t("onboarding.goals.save"), icon: "💰" },
    { id: "debt", label: t("onboarding.goals.debt"), icon: "💳" },
    { id: "house", label: t("onboarding.goals.house"), icon: "🏠" },
    { id: "car", label: t("onboarding.goals.car"), icon: "🚗" },
    { id: "tet", label: t("onboarding.goals.tet"), icon: "🧧" },
    { id: "education", label: t("onboarding.goals.education"), icon: "🎓" },
    { id: "invest", label: t("onboarding.goals.invest"), icon: "📈" },
    { id: "retirement", label: t("onboarding.goals.retirement"), icon: "🏖️" },
  ];

  const riskLevels = [
    { id: "conservative", label: t("onboarding.riskLevels.conservative.label"), desc: t("onboarding.riskLevels.conservative.desc") },
    { id: "moderate", label: t("onboarding.riskLevels.moderate.label"), desc: t("onboarding.riskLevels.moderate.desc") },
    { id: "aggressive", label: t("onboarding.riskLevels.aggressive.label"), desc: t("onboarding.riskLevels.aggressive.desc") },
  ];

  const toggleGoal = (goalId: string) => {
    setFormData((prev) => ({
      ...prev,
      financial_goals: prev.financial_goals.includes(goalId)
        ? prev.financial_goals.filter((g) => g !== goalId)
        : [...prev.financial_goals, goalId],
    }));
  };

  const handleComplete = async () => {
    setIsLoading(true);
    try {
      // Update user profile with onboarding data
      const profileFormData = new FormData();
      profileFormData.append("preferences", JSON.stringify({
        financial_goals: formData.financial_goals,
        risk_tolerance: formData.risk_tolerance,
        onboarding_completed: true,
      }));
      
      await fetch(`${API_BASE_URL}/auth/profile`, {
        method: "PATCH",
        headers: { Authorization: getAuthHeaders().Authorization || "" },
        body: profileFormData,
      });

      // Create first account if provided
      if (formData.first_account_name.trim()) {
        await fetch(`${API_BASE_URL}/budget/accounts`, {
          method: "POST",
          headers: getAuthHeaders(),
          body: JSON.stringify({
            account_name: formData.first_account_name,
            account_type: "checking",
            currency: "VND",
            current_balance: 0,
          }),
        });
      }

      toast({
        title: t("onboarding.setupComplete"),
        description: t("onboarding.welcomeFinSight"),
      });
      
      navigate("/app/dashboard");
    } catch (error) {
      console.error("Onboarding error:", error);
      toast({
        title: t("onboarding.error"),
        variant: "destructive",
      });
    } finally {
      setIsLoading(false);
    }
  };

  const handleNext = () => {
    if (step === 1 && !formData.language_preference) {
      return;
    }
    if (step === 2 && formData.financial_goals.length === 0) {
      toast({
        title: t("onboarding.selectGoalError"),
        variant: "destructive",
      });
      return;
    }
    if (step < 4) {
      setStep(step + 1);
    } else {
      handleComplete();
    }
  };

  return (
    <div className="max-w-md mx-auto">
      {/* Progress bar */}
      <div className="mb-6">
        <div className="flex justify-between mb-2">
          {[1, 2, 3, 4].map((s) => (
            <div
              key={s}
              className={cn(
                "flex-1 h-2 rounded-full mx-1 transition-colors",
                s <= step ? "bg-primary" : "bg-muted"
              )}
            />
          ))}
        </div>
        <p className="text-sm text-center text-muted-foreground">
          {t("onboarding.stepCount", { step })}
        </p>
      </div>

      {/* Step 1: Language & Basics */}
      {step === 1 && (
        <div className="space-y-6">
          <div className="text-center">
            <Globe className="w-12 h-12 mx-auto mb-4 text-primary" />
            <h2 className="text-xl font-bold text-foreground mb-2">
              {t("onboarding.welcomeTitle")}
            </h2>
            <p className="text-sm text-muted-foreground">
              {t("onboarding.welcomeSubtitle")}
            </p>
          </div>

          <div className="space-y-4">
            <div className="space-y-2">
              <Label>{t("onboarding.languageLabel")}</Label>
              <div className="grid grid-cols-2 gap-3">
                <Card
                  className={cn(
                    "p-4 cursor-pointer transition-all hover:shadow-md text-center",
                    formData.language_preference === "vi" ? "border-primary bg-primary/5" : "border-border"
                  )}
                  onClick={() => {
                    setFormData({ ...formData, language_preference: "vi" });
                    setLanguage("vi");
                  }}
                >
                  <div className="text-2xl mb-1">🇻🇳</div>
                  <div className="text-sm font-medium">Tiếng Việt</div>
                </Card>
                <Card
                  className={cn(
                    "p-4 cursor-pointer transition-all hover:shadow-md text-center",
                    formData.language_preference === "en" ? "border-primary bg-primary/5" : "border-border"
                  )}
                  onClick={() => {
                    setFormData({ ...formData, language_preference: "en" });
                    setLanguage("en");
                  }}
                >
                  <div className="text-2xl mb-1">🇺🇸</div>
                  <div className="text-sm font-medium">English</div>
                </Card>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Step 2: Financial Goals */}
      {step === 2 && (
        <div className="space-y-6">
          <div className="text-center">
            <Target className="w-12 h-12 mx-auto mb-4 text-primary" />
            <h2 className="text-xl font-bold text-foreground mb-2">
              {t("onboarding.goalsTitle")}
            </h2>
            <p className="text-sm text-muted-foreground">
              {t("onboarding.goalsSubtitle")}
            </p>
          </div>

          <div className="grid grid-cols-2 gap-3">
            {goals.map((goal) => (
              <Card
                key={goal.id}
                className={cn(
                  "p-4 cursor-pointer transition-all hover:shadow-md",
                  formData.financial_goals.includes(goal.id)
                    ? "border-primary bg-primary/5"
                    : "border-border"
                )}
                onClick={() => toggleGoal(goal.id)}
              >
                <div className="text-3xl mb-2">{goal.icon}</div>
                <div className="text-sm font-medium">{goal.label}</div>
              </Card>
            ))}
          </div>
        </div>
      )}

      {/* Step 3: Risk Profile & Income */}
      {step === 3 && (
        <div className="space-y-6">
          <div className="text-center">
            <User className="w-12 h-12 mx-auto mb-4 text-primary" />
            <h2 className="text-xl font-bold text-foreground mb-2">
              {t("onboarding.profileTitle")}
            </h2>
            <p className="text-sm text-muted-foreground">
              {t("onboarding.profileSubtitle")}
            </p>
          </div>

          <div className="space-y-4">
            <div className="space-y-2">
              <Label>{t("onboarding.riskLabel")}</Label>
              <div className="space-y-2">
                {riskLevels.map((level) => (
                  <Card
                    key={level.id}
                    className={cn(
                      "p-3 cursor-pointer transition-all hover:shadow-md",
                      formData.risk_tolerance === level.id
                        ? "border-primary bg-primary/5"
                        : "border-border"
                    )}
                    onClick={() => setFormData({ ...formData, risk_tolerance: level.id })}
                  >
                    <div className="font-medium">{level.label}</div>
                    <div className="text-xs text-muted-foreground">{level.desc}</div>
                  </Card>
                ))}
              </div>
            </div>

            <div className="space-y-2">
              <Label>{t("onboarding.incomeLabel")}</Label>
              <Input
                type="number"
                placeholder={t("onboarding.incomePlaceholder")}
                value={formData.monthly_income || ""}
                onChange={(e) =>
                  setFormData({ ...formData, monthly_income: e.target.value ? Number(e.target.value) : null })
                }
              />
              <p className="text-xs text-muted-foreground">
                {t("onboarding.incomeHint")}
              </p>
            </div>
          </div>
        </div>
      )}

      {/* Step 4: First Account */}
      {step === 4 && (
        <div className="space-y-6">
          <div className="text-center">
            <Wallet className="w-12 h-12 mx-auto mb-4 text-primary" />
            <h2 className="text-xl font-bold text-foreground mb-2">
              {t("onboarding.accountTitle")}
            </h2>
            <p className="text-sm text-muted-foreground">
              {t("onboarding.accountSubtitle")}
            </p>
          </div>

          <div className="space-y-4">
            <div className="space-y-2">
              <Label>{t("onboarding.accountNameLabel")}</Label>
              <Input
                placeholder={t("onboarding.accountNamePlaceholder")}
                value={formData.first_account_name}
                onChange={(e) =>
                  setFormData({ ...formData, first_account_name: e.target.value })
                }
              />
            </div>

            <div className="bg-muted/50 rounded-lg p-4">
              <h4 className="font-medium mb-2">
                {t("onboarding.tipTitle")}
              </h4>
              <p className="text-sm text-muted-foreground">
                {t("onboarding.tipText")}
              </p>
            </div>
          </div>
        </div>
      )}

      {/* Navigation buttons */}
      <div className="mt-8 flex gap-3">
        {step > 1 && (
          <Button
            type="button"
            variant="outline"
            onClick={() => setStep(step - 1)}
            className="flex-1"
            disabled={isLoading}
          >
            {t("onboarding.back")}
          </Button>
        )}
        <Button
          type="button"
          onClick={handleNext}
          className="flex-1 bg-gradient-primary"
          disabled={isLoading}
        >
          {isLoading ? (
            <Loader2 className="w-4 h-4 animate-spin" />
          ) : step === 4 ? (
            t("onboarding.complete")
          ) : (
            t("onboarding.continue")
          )}
        </Button>
      </div>

      {/* Skip option */}
      {step < 4 && (
        <button
          onClick={() => navigate("/app/dashboard")}
          className="w-full mt-4 text-sm text-muted-foreground hover:text-foreground transition-colors"
        >
          {t("onboarding.skip")}
        </button>
      )}
    </div>
  );
}
