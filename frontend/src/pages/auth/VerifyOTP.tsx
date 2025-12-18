import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useToast } from "@/hooks/use-toast";
import { useTranslation } from "@/i18n";

export default function VerifyOTP() {
  const navigate = useNavigate();
  const { toast } = useToast();
  const { t } = useTranslation();
  const [otp, setOtp] = useState(["", "", "", "", "", ""]);

  const handleChange = (index: number, value: string) => {
    if (value.length > 1) return;
    
    const newOtp = [...otp];
    newOtp[index] = value;
    setOtp(newOtp);

    // Auto focus next input
    if (value && index < 5) {
      const nextInput = document.getElementById(`otp-${index + 1}`);
      nextInput?.focus();
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const otpValue = otp.join("");

    if (otpValue.length !== 6) {
      toast({
        title: t("auth.verifyOtp.errorTitle"),
        description: t("auth.verifyOtp.invalidOtp"),
        variant: "destructive",
      });
      return;
    }

    toast({
      title: t("auth.verifyOtp.success"),
      description: t("auth.verifyOtp.successDesc"),
    });

    navigate("/auth/onboarding");
  };

  const handleResend = () => {
    toast({
      title: t("auth.verifyOtp.resendSuccess"),
      description: t("auth.verifyOtp.resendDesc"),
    });
  };

  return (
    <div>
      <div className="text-center mb-6">
        <h2 className="text-2xl font-bold text-foreground">{t("auth.verifyOtp.title")}</h2>
        <p className="text-sm text-muted-foreground mt-1">
          {t("auth.verifyOtp.subtitle", { phone: "0912***678" })}
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-6">
        <div className="flex gap-2 justify-center">
          {otp.map((digit, index) => (
            <Input
              key={index}
              id={`otp-${index}`}
              type="text"
              inputMode="numeric"
              maxLength={1}
              value={digit}
              onChange={(e) => handleChange(index, e.target.value)}
              className="w-12 h-12 text-center text-lg font-semibold"
              required
            />
          ))}
        </div>

        <div className="text-center">
          <button
            type="button"
            onClick={handleResend}
            className="text-sm text-primary hover:underline"
          >
            {t("auth.verifyOtp.resend")}
          </button>
        </div>

        <Button type="submit" className="w-full bg-gradient-primary">
          {t("auth.verifyOtp.submit")}
        </Button>
      </form>
    </div>
  );
}
