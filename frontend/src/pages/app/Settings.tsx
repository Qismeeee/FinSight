import { useState } from "react";
import { PageContainer } from "@/components/layout/PageContainer";
import { Card } from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Label } from "@/components/ui/label";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { useAuthStore } from "@/store/useAuthStore";
import { AvatarUpload } from "@/components/user/AvatarUpload";
import { Separator } from "@/components/ui/separator";
import { toast } from "sonner";
import { Loader2, Database, Trash2 } from "lucide-react";
import { apiRequest, API_BASE_URL } from "@/utils/api";
import { useTranslation, Language } from "@/i18n";

export default function Settings() {
  const { user } = useAuthStore();
  const { t, language, setLanguage } = useTranslation();
  const [seedingData, setSeedingData] = useState(false);
  const [clearingData, setClearingData] = useState(false);

  const handleSeedDemoData = async () => {
    setSeedingData(true);
    try {
      const result = await apiRequest<{ status: string; message: string; data_created: { transactions: number; budgets: number; goals: number } }>(
        `${API_BASE_URL}/dev/seed-demo-data`,
        { method: "POST" }
      );
      toast.success(
        t("settings.demoDataCreated", {
          transactions: result.data_created.transactions,
          budgets: result.data_created.budgets,
          goals: result.data_created.goals,
        })
      );
      window.location.reload();
    } catch (error) {
      toast.error(t("settings.demoDataError") + ": " + (error instanceof Error ? error.message : "Unknown error"));
    } finally {
      setSeedingData(false);
    }
  };

  const handleClearDemoData = async () => {
    setClearingData(true);
    try {
      await apiRequest(`${API_BASE_URL}/dev/clear-demo-data`, { method: "DELETE" });
      toast.success(t("settings.demoDataCleared"));
      window.location.reload();
    } catch (error) {
      toast.error(t("settings.clearDataError") + ": " + (error instanceof Error ? error.message : "Unknown error"));
    } finally {
      setClearingData(false);
    }
  };

  return (
    <PageContainer title={t("settings.title")} description={t("settings.description")}>
      <Tabs defaultValue="profile" className="space-y-6">
        <TabsList className="grid w-full grid-cols-5">
          <TabsTrigger value="profile">{t("settings.profile")}</TabsTrigger>
          <TabsTrigger value="notifications">{t("settings.notifications")}</TabsTrigger>
          <TabsTrigger value="security">{t("settings.security")}</TabsTrigger>
          <TabsTrigger value="preferences">{t("settings.preferences")}</TabsTrigger>
          <TabsTrigger value="dev">{t("settings.dev")}</TabsTrigger>
        </TabsList>

        <TabsContent value="profile">
          <Card className="p-6">
            <h3 className="font-semibold mb-6">{t("settings.personalInfo")}</h3>
            
            <AvatarUpload 
              currentAvatar={user?.avatar}
              userName={user?.name || "User"}
            />

            <Separator className="my-8" />

            <div className="space-y-4 max-w-md">
              <div className="space-y-2">
                <Label>{t("settings.fullName")}</Label>
                <Input defaultValue={user?.name} />
              </div>
              <div className="space-y-2">
                <Label>{t("settings.email")}</Label>
                <Input type="email" defaultValue={user?.email} />
              </div>
              <div className="space-y-2">
                <Label>{t("settings.phone")}</Label>
                <Input type="tel" defaultValue={user?.phone} />
              </div>
              <Button className="bg-gradient-primary">{t("settings.saveChanges")}</Button>
            </div>
          </Card>
        </TabsContent>

        <TabsContent value="notifications">
          <Card className="p-6">
            <h3 className="font-semibold mb-6">{t("settings.notificationSettings")}</h3>
            <div className="space-y-4">
              <div className="flex items-center justify-between py-3">
                <div>
                  <p className="font-medium">{t("settings.budgetAlert")}</p>
                  <p className="text-sm text-muted-foreground">
                    {t("settings.budgetAlertDesc")}
                  </p>
                </div>
                <Switch defaultChecked />
              </div>
              <div className="flex items-center justify-between py-3 border-t">
                <div>
                  <p className="font-medium">{t("settings.tetReminder")}</p>
                  <p className="text-sm text-muted-foreground">
                    {t("settings.tetReminderDesc")}
                  </p>
                </div>
                <Switch defaultChecked />
              </div>
              <div className="flex items-center justify-between py-3 border-t">
                <div>
                  <p className="font-medium">{t("settings.billReminder")}</p>
                  <p className="text-sm text-muted-foreground">
                    {t("settings.billReminderDesc")}
                  </p>
                </div>
                <Switch />
              </div>
              <div className="flex items-center justify-between py-3 border-t">
                <div>
                  <p className="font-medium">{t("settings.aiSummary")}</p>
                  <p className="text-sm text-muted-foreground">
                    {t("settings.aiSummaryDesc")}
                  </p>
                </div>
                <Switch defaultChecked />
              </div>
            </div>
          </Card>
        </TabsContent>

        <TabsContent value="security">
          <Card className="p-6">
            <h3 className="font-semibold mb-6">{t("settings.accountSecurity")}</h3>
            <div className="space-y-4 max-w-md">
              <div className="space-y-2">
                <Label>{t("settings.currentPassword")}</Label>
                <Input type="password" placeholder="••••••••" />
              </div>
              <div className="space-y-2">
                <Label>{t("settings.newPassword")}</Label>
                <Input type="password" placeholder="••••••••" />
              </div>
              <div className="space-y-2">
                <Label>{t("settings.confirmPassword")}</Label>
                <Input type="password" placeholder="••••••••" />
              </div>
              <Button className="bg-gradient-primary">{t("settings.changePassword")}</Button>

              <div className="pt-6 mt-6 border-t">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="font-medium">{t("settings.twoFactor")}</p>
                    <p className="text-sm text-muted-foreground">
                      {t("settings.twoFactorDesc")}
                    </p>
                  </div>
                  <Switch />
                </div>
              </div>
            </div>
          </Card>
        </TabsContent>

        <TabsContent value="preferences">
          <Card className="p-6">
            <h3 className="font-semibold mb-6">{t("settings.displayPreferences")}</h3>
            <div className="space-y-4">
              <div className="flex items-center justify-between py-3">
                <div>
                  <p className="font-medium">{t("settings.darkMode")}</p>
                  <p className="text-sm text-muted-foreground">
                    {t("settings.darkModeDesc")}
                  </p>
                </div>
                <Switch />
              </div>
              <div className="py-3 border-t">
                <p className="font-medium mb-3">{t("settings.currencyFormat")}</p>
                <div className="flex gap-3">
                  <Button variant="outline" size="sm">1.500.000 đ</Button>
                  <Button variant="outline" size="sm">1.5M đ</Button>
                </div>
              </div>
              <div className="py-3 border-t">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="font-medium">{t("settings.language")}</p>
                    <p className="text-sm text-muted-foreground">
                      {language === 'vi' ? t("common.vietnamese") : t("common.english")}
                    </p>
                  </div>
                  <div className="flex gap-2">
                    <Button
                      variant={language === 'vi' ? 'default' : 'outline'}
                      size="sm"
                      onClick={() => setLanguage('vi')}
                      className={language === 'vi' ? 'bg-gradient-primary' : ''}
                    >
                      🇻🇳 {t("common.vietnamese")}
                    </Button>
                    <Button
                      variant={language === 'en' ? 'default' : 'outline'}
                      size="sm"
                      onClick={() => setLanguage('en')}
                      className={language === 'en' ? 'bg-gradient-primary' : ''}
                    >
                      🇺🇸 {t("common.english")}
                    </Button>
                  </div>
                </div>
              </div>
            </div>
          </Card>
        </TabsContent>

        <TabsContent value="dev">
          <Card className="p-6">
            <h3 className="font-semibold mb-2">{t("settings.devTools")}</h3>
            <p className="text-sm text-muted-foreground mb-6">
              {t("settings.devToolsDesc")}
            </p>
            
            <div className="space-y-6">
              <div className="p-4 border rounded-lg bg-muted/30">
                <div className="flex items-start gap-4">
                  <div className="p-2 rounded-lg bg-primary/10">
                    <Database className="h-6 w-6 text-primary" />
                  </div>
                  <div className="flex-1">
                    <h4 className="font-medium mb-1">{t("settings.seedDemoData")}</h4>
                    <p className="text-sm text-muted-foreground mb-3">
                      {t("settings.seedDemoDataDesc")}
                    </p>
                    <Button 
                      onClick={handleSeedDemoData} 
                      disabled={seedingData}
                      className="bg-gradient-primary"
                    >
                      {seedingData && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
                      {seedingData ? t("settings.seedingData") : t("settings.seedDemoDataBtn")}
                    </Button>
                  </div>
                </div>
              </div>

              <div className="p-4 border rounded-lg bg-destructive/5 border-destructive/20">
                <div className="flex items-start gap-4">
                  <div className="p-2 rounded-lg bg-destructive/10">
                    <Trash2 className="h-6 w-6 text-destructive" />
                  </div>
                  <div className="flex-1">
                    <h4 className="font-medium mb-1 text-destructive">{t("settings.clearData")}</h4>
                    <p className="text-sm text-muted-foreground mb-3">
                      {t("settings.clearDataDesc")}
                    </p>
                    <Button 
                      variant="destructive"
                      onClick={handleClearDemoData} 
                      disabled={clearingData}
                    >
                      {clearingData && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
                      {clearingData ? t("settings.clearingData") : t("settings.clearDataBtn")}
                    </Button>
                  </div>
                </div>
              </div>
            </div>
          </Card>
        </TabsContent>
      </Tabs>
    </PageContainer>
  );
}
