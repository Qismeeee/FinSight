import { NavLink } from "@/components/NavLink";
import {
  LayoutDashboard,
  Receipt,
  Wallet,
  MessageSquare,
  Menu,
} from "lucide-react";
import {
  Sheet,
  SheetContent,
  SheetTrigger,
} from "@/components/ui/sheet";
import { useState } from "react";
import { useTranslation } from "@/i18n";

export function BottomNav() {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);

  const mainItems = [
    { to: "/app/dashboard", label: t("nav.dashboard"), icon: LayoutDashboard },
    { to: "/app/transactions", label: t("nav.transactions"), icon: Receipt },
    { to: "/app/budget", label: t("nav.budget"), icon: Wallet },
    { to: "/app/assistant", label: t("nav.assistant"), icon: MessageSquare },
  ];

  const moreItems = [
    { to: "/app/goals", label: t("nav.goals"), icon: "🎯" },
    { to: "/app/analytics", label: t("nav.analytics"), icon: "📊" },
    { to: "/app/family", label: t("nav.family"), icon: "👨‍👩‍👧‍👦" },
    { to: "/app/settings", label: t("nav.settings"), icon: "⚙️" },
    { to: "/app/help", label: t("nav.help"), icon: "❓" },
  ];

  return (
    <nav className="lg:hidden fixed bottom-0 left-0 right-0 bg-card border-t border-border z-50">
      <div className="grid grid-cols-5 h-16">
        {mainItems.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            className="flex flex-col items-center justify-center gap-1 text-muted-foreground hover:text-foreground transition-colors"
            activeClassName="text-primary"
          >
            <item.icon className="w-5 h-5" />
            <span className="text-xs">{item.label}</span>
          </NavLink>
        ))}
        
        <Sheet open={open} onOpenChange={setOpen}>
          <SheetTrigger asChild>
            <button className="flex flex-col items-center justify-center gap-1 text-muted-foreground hover:text-foreground transition-colors">
              <Menu className="w-5 h-5" />
              <span className="text-xs">{t("nav.more")}</span>
            </button>
          </SheetTrigger>
          <SheetContent side="bottom" className="h-auto">
            <div className="py-4">
              <h3 className="text-lg font-semibold mb-4">{t("nav.more")}</h3>
              <div className="grid grid-cols-2 gap-3">
                {moreItems.map((item) => (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    onClick={() => setOpen(false)}
                    className="flex items-center gap-3 p-3 rounded-lg bg-muted/50 hover:bg-muted transition-colors"
                  >
                    <span className="text-2xl">{item.icon}</span>
                    <span className="text-sm font-medium">{item.label}</span>
                  </NavLink>
                ))}
              </div>
            </div>
          </SheetContent>
        </Sheet>
      </div>
    </nav>
  );
}
