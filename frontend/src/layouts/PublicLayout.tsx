import { Link, Outlet, useLocation } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Sparkles, Facebook, Twitter, Instagram, Linkedin, Mail } from "lucide-react";
import { useState, useEffect } from "react";
import { toast } from "sonner";
import { useTranslation } from "@/i18n";

export function PublicLayout() {
  const [email, setEmail] = useState("");
  const location = useLocation();
  const { t } = useTranslation();

  useEffect(() => {
    if (location.hash) {
      const element = document.querySelector(location.hash);
      if (element) {
        setTimeout(() => {
          element.scrollIntoView({ behavior: "smooth", block: "start" });
        }, 100);
      }
    }
  }, [location]);

  const handleNavClick = (e: React.MouseEvent<HTMLAnchorElement>, hash: string) => {
    e.preventDefault();
    const element = document.querySelector(hash);
    if (element) {
      element.scrollIntoView({ behavior: "smooth", block: "start" });
      window.history.pushState(null, "", hash);
    }
  };

  const handleNewsletterSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (email && email.includes("@")) {
      toast.success(t("common.success"));
      setEmail("");
    } else {
      toast.error(t("errors.validationError"));
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-background">
      <header className="sticky top-0 z-50 bg-white backdrop-blur-sm border-b border-gray-100">
        <div className="container mx-auto px-4 h-16 flex items-center justify-between">
          <Link to="/" className="flex items-center gap-3 hover:opacity-80 transition-opacity">
            <div className="w-10 h-10 bg-gradient-primary rounded-lg flex items-center justify-center">
              <Sparkles className="w-6 h-6 text-white" />
            </div>
            <div className="flex flex-col">
              <span className="text-xl font-bold text-foreground">FinSight</span>
              <span className="text-[10px] text-gray-500 hidden sm:block">{t("header.tagline")}</span>
            </div>
          </Link>

          <nav className="hidden md:flex items-center gap-8">
            <Link to="/" className="text-sm font-medium text-muted-foreground hover:text-foreground transition-colors">
              {t("landing.nav.home")}
            </Link>
            <a href="#features" onClick={(e) => handleNavClick(e, "#features")} className="text-sm font-medium text-muted-foreground hover:text-foreground transition-colors cursor-pointer">
              {t("landing.nav.features")}
            </a>
            <a href="#pricing" onClick={(e) => handleNavClick(e, "#pricing")} className="text-sm font-medium text-muted-foreground hover:text-foreground transition-colors cursor-pointer">
              {t("landing.nav.pricing")}
            </a>
            <a href="#faq" onClick={(e) => handleNavClick(e, "#faq")} className="text-sm font-medium text-muted-foreground hover:text-foreground transition-colors cursor-pointer">
              {t("landing.nav.faq")}
            </a>
          </nav>

          <div className="flex items-center gap-3">
            <Link to="/auth/login" className="text-sm font-medium text-muted-foreground hover:text-foreground transition-colors">
              {t("landing.nav.login")}
            </Link>
            <Button asChild size="sm" className="bg-gradient-primary">
              <Link to="/auth/register">{t("landing.nav.getStarted")}</Link>
            </Button>
          </div>
        </div>
      </header>

      <main className="flex-1">
        <Outlet />
      </main>

      <footer className="bg-gray-900 text-gray-300 mt-auto">
        <div className="container mx-auto px-4 py-12">
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-8 mb-8">
            {/* About Column */}
            <div className="lg:col-span-2">
              <div className="flex items-center gap-3 mb-4">
                <div className="w-10 h-10 bg-gradient-primary rounded-lg flex items-center justify-center">
                  <Sparkles className="w-6 h-6 text-white" />
                </div>
                <h3 className="font-bold text-xl text-white">FinSight</h3>
              </div>
              <p className="text-sm text-gray-400 mb-4 leading-relaxed">
                {t("landing.footer.about")}
              </p>
              
              {/* Newsletter */}
              <form onSubmit={handleNewsletterSubmit} className="mt-6">
                <label className="text-sm font-medium text-white block mb-2">
                  {t("landing.footer.newsletter")}
                </label>
                <div className="flex gap-2">
                  <Input 
                    type="email"
                    placeholder={t("landing.footer.newsletterPlaceholder")}
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    className="bg-gray-800 border-gray-700 text-white placeholder:text-gray-500"
                    required
                  />
                  <Button type="submit" className="bg-gradient-primary whitespace-nowrap">
                    {t("landing.footer.subscribe")}
                  </Button>
                </div>
              </form>
            </div>

            {/* Products Column */}
            <div>
              <h4 className="font-semibold text-white mb-4">{t("landing.footer.products")}</h4>
              <ul className="space-y-2 text-sm">
                <li><Link to="/#features" className="hover:text-white transition-colors">{t("landing.nav.features")}</Link></li>
                <li><Link to="/#pricing" className="hover:text-white transition-colors">{t("landing.nav.pricing")}</Link></li>
                <li><Link to="/app/dashboard" className="hover:text-white transition-colors">Demo</Link></li>
                <li><a href="#" className="hover:text-white transition-colors">{t("common.back").toLowerCase() === "quay lại" ? "Ứng dụng di động" : "Mobile App"}</a></li>
                <li><a href="#" className="hover:text-white transition-colors">API</a></li>
              </ul>
            </div>

            {/* Support Column */}
            <div>
              <h4 className="font-semibold text-white mb-4">{t("landing.footer.support")}</h4>
              <ul className="space-y-2 text-sm">
                <li><Link to="/#faq" className="hover:text-white transition-colors">{t("landing.nav.faq")}</Link></li>
                <li><a href="#" className="hover:text-white transition-colors">{t("admin.menu.documents")}</a></li>
                <li><a href="#" className="hover:text-white transition-colors">{t("common.back").toLowerCase() === "quay lại" ? "Hướng dẫn sử dụng" : "User Guide"}</a></li>
                <li><a href="#" className="hover:text-white transition-colors">{t("help.contact.title")}</a></li>
                <li><a href="#" className="hover:text-white transition-colors">{t("common.back").toLowerCase() === "quay lại" ? "Báo cáo lỗi" : "Bug Report"}</a></li>
              </ul>
            </div>

            {/* Company Column */}
            <div>
              <h4 className="font-semibold text-white mb-4">{t("landing.footer.company")}</h4>
              <ul className="space-y-2 text-sm mb-6">
                <li><a href="#" className="hover:text-white transition-colors">{t("common.back").toLowerCase() === "quay lại" ? "Giới thiệu" : "About Us"}</a></li>
                <li><a href="#" className="hover:text-white transition-colors">{t("common.back").toLowerCase() === "quay lại" ? "Tuyển dụng" : "Careers"}</a></li>
                <li><a href="#" className="hover:text-white transition-colors">{t("landing.footer.terms")}</a></li>
                <li><a href="#" className="hover:text-white transition-colors">{t("landing.footer.privacy")}</a></li>
              </ul>
              
              {/* Social Media */}
              <div>
                <h5 className="font-semibold text-white mb-3 text-sm">{t("common.back").toLowerCase() === "quay lại" ? "Mạng xã hội" : "Social Media"}</h5>
                <div className="flex gap-3">
                  <a href="#" className="w-9 h-9 bg-gray-800 rounded-lg flex items-center justify-center hover:bg-primary transition-colors">
                    <Facebook className="w-4 h-4" />
                  </a>
                  <a href="#" className="w-9 h-9 bg-gray-800 rounded-lg flex items-center justify-center hover:bg-primary transition-colors">
                    <Instagram className="w-4 h-4" />
                  </a>
                  <a href="#" className="w-9 h-9 bg-gray-800 rounded-lg flex items-center justify-center hover:bg-primary transition-colors">
                    <Linkedin className="w-4 h-4" />
                  </a>
                  <a href="#" className="w-9 h-9 bg-gray-800 rounded-lg flex items-center justify-center hover:bg-primary transition-colors">
                    <Mail className="w-4 h-4" />
                  </a>
                </div>
              </div>
            </div>
          </div>

          <div className="pt-8 border-t border-gray-800">
            <div className="flex flex-col md:flex-row justify-between items-center gap-4 text-sm">
              <p className="text-gray-400">{t("landing.footer.allRights")}</p>
              <div className="flex gap-6 text-gray-400">
                <a href="#" className="hover:text-white transition-colors">{t("landing.footer.terms")}</a>
                <a href="#" className="hover:text-white transition-colors">{t("landing.footer.privacy")}</a>
                <a href="#" className="hover:text-white transition-colors">{t("landing.footer.cookies")}</a>
              </div>
            </div>
          </div>
        </div>
      </footer>
    </div>
  );
}
