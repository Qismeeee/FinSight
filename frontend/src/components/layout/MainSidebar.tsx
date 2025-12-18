import { NavLink } from "@/components/NavLink";
import { cn } from "@/lib/utils";
import logo from "@/assets/logo.png";
import { Input } from "@/components/ui/input";
import { Search } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "@/i18n";
import {
  LayoutDashboard,
  Receipt,
  Wallet,
  Target,
  PiggyBank,
  Repeat,
  MessageSquare,
  BarChart3,
  Users,
  Settings,
  HelpCircle,
  Shield,
  FileText,
} from "lucide-react";
import { useAuthStore } from "@/store/useAuthStore";

interface MainSidebarProps {
  className?: string;
}

export function MainSidebar({ className }: MainSidebarProps) {
  const { t } = useTranslation();
  const [searchQuery, setSearchQuery] = useState("");
  const { user } = useAuthStore();

  const menuGroups = [
    {
      label: t("nav.groups.money"),
      items: [
        { to: "/app/dashboard", label: t("nav.dashboard"), icon: LayoutDashboard },
        { to: "/app/transactions", label: t("nav.transactions"), icon: Receipt },
        { to: "/app/budget", label: t("nav.budget"), icon: Wallet },
        { to: "/app/goals", label: t("nav.goals"), icon: Target },
        { to: "/app/savings-goals", label: t("nav.savingsGoals"), icon: PiggyBank },
        { to: "/app/recurring", label: t("nav.recurring"), icon: Repeat },
      ],
    },
    {
      label: t("nav.groups.smart"),
      items: [
        { to: "/app/assistant", label: t("nav.assistant"), icon: MessageSquare },
        { to: "/app/analytics", label: t("nav.analytics"), icon: BarChart3 },
      ],
    },
    {
      label: t("nav.groups.account"),
      items: [
        { to: "/app/family", label: t("nav.family"), icon: Users },
        { to: "/app/settings", label: t("nav.settings"), icon: Settings },
        { to: "/app/help", label: t("nav.help"), icon: HelpCircle },
      ],
    },
  ];

  const allMenuItems = menuGroups.flatMap(group => group.items);
  const filteredGroups = searchQuery
    ? [{
        label: t("nav.searchResults"),
        items: allMenuItems.filter(item =>
          item.label.toLowerCase().includes(searchQuery.toLowerCase())
        ),
      }]
    : menuGroups;

  return (
    <aside className={cn("hidden lg:flex lg:flex-col lg:w-64 lg:fixed lg:inset-y-0 bg-white dark:bg-gray-900 border-r border-gray-100 dark:border-gray-800 z-40", className)}>
      {/* Thin gradient strip at top */}
      <div className="h-1 bg-gradient-primary glow-primary-subtle"></div>
      
      {/* Clean header section */}
      <div className="px-4 py-5 border-b border-gray-100 dark:border-gray-800">
        <div className="flex items-center gap-2">
          <img 
            src={logo} 
            alt="FinSight Logo" 
            className="h-12 w-12 object-contain flex-shrink-0 transition-all duration-300 hover:scale-110 hover:drop-shadow-lg" 
          />
          <div className="flex flex-col">
            <h1 className="text-xl font-bold text-gray-900 dark:text-white text-enhanced">
              FinSight
            </h1>
            <span className="text-[10px] text-muted-foreground">{t("nav.subtitle")}</span>
          </div>
        </div>
      </div>

      {/* Search bar */}
      <div className="px-4 py-3 border-b border-gray-100 dark:border-gray-800">
        <div className="relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-gray-400" />
          <Input
            type="text"
            placeholder={t("nav.searchPlaceholder")}
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="pl-9 h-9 text-sm bg-gray-50 dark:bg-gray-800 border-gray-200 dark:border-gray-700 focus:bg-white dark:focus:bg-gray-900 dark:text-white"
          />
        </div>
      </div>

      <nav className="flex-1 p-4 space-y-6 overflow-y-auto">
        {filteredGroups.map((group) => (
          <div key={group.label}>
            <h3 className="px-3 mb-2 text-xs font-semibold text-gray-400 dark:text-gray-500 uppercase tracking-wider">
              {group.label}
            </h3>
            <div className="space-y-1">
              {group.items.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  className="group flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium text-foreground hover:text-primary hover:bg-primary/5 dark:text-foreground dark:hover:bg-primary/10 hover:shadow-sm hover:translate-x-0.5 transition-all duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50"
                  activeClassName="bg-gradient-to-r from-primary to-primary/90 text-white shadow-md shadow-primary/20 hover:bg-primary hover:text-white hover:translate-x-0 glow-primary-subtle"
                >
                  <item.icon className="w-5 h-5 flex-shrink-0 transition-transform duration-200 group-hover:scale-110" />
                  <span className="transition-all duration-200">{item.label}</span>
                </NavLink>
              ))}
            </div>
          </div>
        ))}

        {/* Admin Section - Only visible for admin users */}
        {user?.role === 'admin' && (
          <div>
            <h3 className="px-3 mb-2 text-xs font-semibold text-gray-400 dark:text-gray-500 uppercase tracking-wider">
              {t('admin.sectionTitle')}
            </h3>
            <div className="space-y-1">
              <NavLink
                to="/app/admin"
                className="group flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium text-foreground hover:text-primary hover:bg-primary/5 dark:text-foreground dark:hover:bg-primary/10 hover:shadow-sm hover:translate-x-0.5 transition-all duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50"
                activeClassName="bg-gradient-to-r from-primary to-primary/90 text-white shadow-md shadow-primary/20 hover:bg-primary hover:text-white hover:translate-x-0 glow-primary-subtle"
              >
                <Shield className="w-5 h-5 flex-shrink-0 transition-transform duration-200 group-hover:scale-110" />
                <span className="transition-all duration-200">{t('admin.menu.dashboard')}</span>
              </NavLink>
              <NavLink
                to="/app/admin/documents"
                className="group flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium text-foreground hover:text-primary hover:bg-primary/5 dark:text-foreground dark:hover:bg-primary/10 hover:shadow-sm hover:translate-x-0.5 transition-all duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/50"
                activeClassName="bg-gradient-to-r from-primary to-primary/90 text-white shadow-md shadow-primary/20 hover:bg-primary hover:text-white hover:translate-x-0 glow-primary-subtle"
              >
                <FileText className="w-5 h-5 flex-shrink-0 transition-transform duration-200 group-hover:scale-110" />
                <span className="transition-all duration-200">{t('admin.menu.documents')}</span>
              </NavLink>
            </div>
          </div>
        )}
      </nav>
    </aside>
  );
}
