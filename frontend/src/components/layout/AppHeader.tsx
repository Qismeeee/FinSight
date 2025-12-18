import { useAuthStore } from "@/store/useAuthStore";
import { getTodayString } from "@/utils/format";
import logo from "@/assets/logo.png";
import { Plus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useNavigate } from "react-router-dom";
import { NotificationDropdown } from "@/components/notifications/NotificationDropdown";
import { UserMenu } from "@/components/user/UserMenu";
import { ThemeToggle } from "@/components/theme/ThemeToggle";
import { LanguageSelector } from "@/components/LanguageSelector";
import { useTranslation } from "@/i18n";

export function AppHeader() {
  const { user } = useAuthStore();
  const navigate = useNavigate();
  const { t } = useTranslation();


  return (
    <header className="sticky top-0 z-50 bg-white/95 dark:bg-gray-900/95 backdrop-blur-xl border-b border-gray-200/50 dark:border-gray-700/50 shadow-md transition-all duration-300">
      <div className="max-w-screen-2xl mx-auto px-4 sm:px-6 py-3 sm:py-4">
        <div className="flex items-center justify-between gap-4">
          {/* Left: Logo + Brand */}
          <div className="flex items-center gap-3 min-w-0">
              <img 
                src={logo} 
                alt="FinSight" 
              className="h-12 w-12 rounded-xl object-contain flex-shrink-0 transition-all duration-300 hover:scale-105 hover:shadow-lg bg-gradient-to-br from-primary/10 to-secondary/10 p-1.5"
              />
            <div className="hidden sm:flex flex-col min-w-0">
              <h1 className="text-xl sm:text-2xl font-bold bg-gradient-to-r from-primary to-secondary bg-clip-text text-transparent leading-tight transition-all duration-300 hover:from-primary/90 hover:to-secondary/90">
                FinSight
              </h1>
              <span className="text-sm text-gray-600 dark:text-gray-300 leading-tight font-medium">
                {t("header.tagline")}
              </span>
            </div>
          </div>

          {/* Center: Date */}
          <div className="hidden lg:flex flex-col items-center text-center">
            <span className="text-sm text-gray-600 dark:text-gray-300">
              {getTodayString()}
            </span>
          </div>

          {/* Right: Actions + User */}
          <div className="flex items-center gap-2 sm:gap-3">
            {/* Language Selector */}
            <LanguageSelector />

            {/* Theme Toggle */}
            <ThemeToggle />

            {/* Notification */}
            <NotificationDropdown />

            {/* CTA Button */}
            <Button
              size="sm"
              onClick={() => navigate("/app/transactions")}
              className="hidden sm:flex items-center gap-1.5 bg-gradient-primary hover:shadow-lg hover:shadow-primary/25 hover:scale-105 text-white transition-all duration-300 group relative overflow-hidden"
            >
              <div className="absolute inset-0 bg-white opacity-0 group-hover:opacity-20 transition-opacity duration-300"></div>
              <Plus className="h-4 w-4 relative z-10 group-hover:rotate-90 transition-transform duration-300" />
              <span className="font-medium relative z-10">{t("dashboard.addTransaction")}</span>
            </Button>

            {/* User Menu */}
            <UserMenu />
          </div>
        </div>
      </div>
    </header>
  );
}
