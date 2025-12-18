import { useState } from "react";
import { PageContainer } from "@/components/layout/PageContainer";
import { Card } from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { useTranslation } from "@/i18n";
import { useQuery } from "@tanstack/react-query";
import {
  getUserStats,
  getRecentUsers,
  getServiceHealth,
  getSystemAnalytics,
  type UserStats,
  type ServiceHealth,
  type RecentUser,
  type SystemAnalytics,
} from "@/services/adminService";
import {
  Users,
  Activity,
  Database,
  TrendingUp,
  AlertCircle,
  CheckCircle,
  Clock,
  Server,
  Cpu,
  HardDrive,
  RefreshCw,
  Loader2,
} from "lucide-react";

export default function Admin() {
  const { t } = useTranslation();
  const [isRefreshing, setIsRefreshing] = useState(false);

  // Fetch real data from APIs
  const { data: userStats, isLoading: statsLoading, refetch: refetchStats } = useQuery({
    queryKey: ["adminUserStats"],
    queryFn: getUserStats,
  });

  const { data: serviceHealth, isLoading: healthLoading, refetch: refetchHealth } = useQuery({
    queryKey: ["adminServiceHealth"],
    queryFn: getServiceHealth,
    refetchInterval: 30000, // Auto-refresh every 30s
  });

  const { data: recentUsers, isLoading: usersLoading, refetch: refetchUsers } = useQuery({
    queryKey: ["adminRecentUsers"],
    queryFn: () => getRecentUsers(10),
  });

  const { data: systemAnalytics, refetch: refetchAnalytics } = useQuery({
    queryKey: ["adminSystemAnalytics"],
    queryFn: getSystemAnalytics,
  });

  const getStatusBadge = (status: string) => {
    const variants: Record<string, { variant: "default" | "secondary" | "destructive" | "outline"; label: string }> = {
      healthy: { variant: "default", label: t("admin.status.healthy") },
      degraded: { variant: "secondary", label: t("admin.status.degraded") },
      unhealthy: { variant: "destructive", label: t("admin.status.unhealthy") },
      active: { variant: "default", label: t("admin.status.active") },
      pending: { variant: "secondary", label: t("admin.status.pending") },
      inactive: { variant: "outline", label: t("admin.status.inactive") },
    };
    const config = variants[status] || { variant: "outline" as const, label: status };
    return <Badge variant={config.variant}>{config.label}</Badge>;
  };

  const handleRefresh = async () => {
    setIsRefreshing(true);
    await Promise.all([
      refetchStats(),
      refetchHealth(),
      refetchUsers(),
      refetchAnalytics(),
    ]);
    setIsRefreshing(false);
  };

  const isLoading = statsLoading || healthLoading || usersLoading;

  if (isLoading) {
    return (
      <PageContainer
        title={t("admin.dashboard.title")}
        description={t("admin.dashboard.description")}
      >
        <div className="flex items-center justify-center h-64">
          <Loader2 className="h-8 w-8 animate-spin text-primary" />
        </div>
      </PageContainer>
    );
  }

  return (
    <PageContainer
      title={t("admin.dashboard.title")}
      description={t("admin.dashboard.description")}
    >
      <Tabs defaultValue="overview" className="space-y-6">
        <TabsList className="grid w-full grid-cols-4">
          <TabsTrigger value="overview">{t("admin.tabs.overview")}</TabsTrigger>
          <TabsTrigger value="users">{t("admin.tabs.users")}</TabsTrigger>
          <TabsTrigger value="services">{t("admin.tabs.services")}</TabsTrigger>
          <TabsTrigger value="analytics">{t("admin.tabs.analytics")}</TabsTrigger>
        </TabsList>

        <TabsContent value="overview" className="space-y-6">
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
            <Card className="p-6">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm text-muted-foreground">{t("admin.stats.totalUsers")}</p>
                  <p className="text-3xl font-bold">{userStats?.totalUsers?.toLocaleString() || 0}</p>
                </div>
                <div className="p-3 rounded-full bg-primary/10">
                  <Users className="h-6 w-6 text-primary" />
                </div>
              </div>
            </Card>

            <Card className="p-6">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm text-muted-foreground">{t("admin.stats.activeToday")}</p>
                  <p className="text-3xl font-bold">{userStats?.activeToday?.toLocaleString() || 0}</p>
                </div>
                <div className="p-3 rounded-full bg-green-500/10">
                  <Activity className="h-6 w-6 text-green-500" />
                </div>
              </div>
            </Card>

            <Card className="p-6">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm text-muted-foreground">{t("admin.stats.newThisWeek")}</p>
                  <p className="text-3xl font-bold">+{userStats?.newThisWeek || 0}</p>
                </div>
                <div className="p-3 rounded-full bg-blue-500/10">
                  <TrendingUp className="h-6 w-6 text-blue-500" />
                </div>
              </div>
            </Card>

            <Card className="p-6">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm text-muted-foreground">{t("admin.stats.avgTransactions")}</p>
                  <p className="text-3xl font-bold">{userStats?.avgTransactionsPerUser || 0}</p>
                </div>
                <div className="p-3 rounded-full bg-purple-500/10">
                  <Database className="h-6 w-6 text-purple-500" />
                </div>
              </div>
            </Card>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card className="p-6">
              <div className="flex items-center justify-between mb-4">
                <h3 className="font-semibold">{t("admin.serviceHealth.title")}</h3>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={handleRefresh}
                  disabled={isRefreshing}
                >
                  <RefreshCw className={`h-4 w-4 mr-2 ${isRefreshing ? 'animate-spin' : ''}`} />
                  {t("common.refresh")}
                </Button>
              </div>
              <div className="space-y-3">
                {(serviceHealth || []).slice(0, 5).map((service) => (
                  <div key={service.name} className="flex items-center justify-between p-2 rounded-lg hover:bg-muted/50">
                    <div className="flex items-center gap-3">
                      {service.status === "healthy" ? (
                        <CheckCircle className="h-4 w-4 text-green-500" />
                      ) : service.status === "degraded" ? (
                        <Clock className="h-4 w-4 text-yellow-500" />
                      ) : (
                        <AlertCircle className="h-4 w-4 text-red-500" />
                      )}
                      <span className="font-medium">{service.name}</span>
                    </div>
                    <div className="flex items-center gap-4">
                      <span className="text-sm text-muted-foreground">{service.responseTime}ms</span>
                      {getStatusBadge(service.status)}
                    </div>
                  </div>
                ))}
              </div>
            </Card>

            <Card className="p-6">
              <h3 className="font-semibold mb-4">{t("admin.recentUsers.title")}</h3>
              <div className="space-y-3">
                {(recentUsers || []).slice(0, 5).map((user) => (
                  <div key={user.id} className="flex items-center justify-between p-2 rounded-lg hover:bg-muted/50">
                    <div>
                      <p className="font-medium">{user.name}</p>
                      <p className="text-sm text-muted-foreground">{user.email}</p>
                    </div>
                    <div className="text-right">
                      {getStatusBadge(user.status)}
                      <p className="text-xs text-muted-foreground mt-1">
                        {user.createdAt ? new Date(user.createdAt).toLocaleDateString() : "N/A"}
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            </Card>
          </div>
        </TabsContent>

        <TabsContent value="users">
          <Card className="p-6">
            <div className="flex items-center justify-between mb-6">
              <h3 className="font-semibold text-lg">{t("admin.userManagement.title")}</h3>
              <Button className="bg-gradient-primary">{t("admin.userManagement.export")}</Button>
            </div>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>{t("admin.userManagement.name")}</TableHead>
                  <TableHead>{t("admin.userManagement.email")}</TableHead>
                  <TableHead>{t("admin.userManagement.created")}</TableHead>
                  <TableHead>{t("admin.userManagement.status")}</TableHead>
                  <TableHead>{t("admin.userManagement.actions")}</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {(recentUsers || []).map((user) => (
                  <TableRow key={user.id}>
                    <TableCell className="font-medium">{user.name}</TableCell>
                    <TableCell>{user.email}</TableCell>
                    <TableCell>{user.createdAt ? new Date(user.createdAt).toLocaleDateString() : "N/A"}</TableCell>
                    <TableCell>{getStatusBadge(user.status)}</TableCell>
                    <TableCell>
                      <Button variant="ghost" size="sm">{t("common.view")}</Button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </Card>
        </TabsContent>

        <TabsContent value="services">
          <Card className="p-6">
            <div className="flex items-center justify-between mb-6">
              <h3 className="font-semibold text-lg">{t("admin.serviceStatus.title")}</h3>
              <Button
                variant="outline"
                onClick={handleRefresh}
                disabled={isRefreshing}
              >
                <RefreshCw className={`h-4 w-4 mr-2 ${isRefreshing ? 'animate-spin' : ''}`} />
                {t("admin.serviceStatus.refreshAll")}
              </Button>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {(serviceHealth || []).map((service) => (
                <Card key={service.name} className="p-4 border">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-3">
                      <div className={`p-2 rounded-lg ${
                        service.status === "healthy" ? "bg-green-500/10" :
                        service.status === "degraded" ? "bg-yellow-500/10" :
                        "bg-red-500/10"
                      }`}>
                        <Server className={`h-5 w-5 ${
                          service.status === "healthy" ? "text-green-500" :
                          service.status === "degraded" ? "text-yellow-500" :
                          "text-red-500"
                        }`} />
                      </div>
                      <div>
                        <p className="font-medium">{service.name}</p>
                        <p className="text-sm text-muted-foreground">{t("admin.serviceStatus.lastCheck")}: {service.lastCheck}</p>
                      </div>
                    </div>
                    <div className="text-right">
                      {getStatusBadge(service.status)}
                      <p className="text-sm text-muted-foreground mt-1">{service.responseTime}ms</p>
                    </div>
                  </div>
                </Card>
              ))}
            </div>
          </Card>
        </TabsContent>

        <TabsContent value="analytics">
          <Card className="p-6">
            <h3 className="font-semibold text-lg mb-6">{t("admin.systemAnalytics.title")}</h3>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
              <div className="p-4 border rounded-lg">
                <div className="flex items-center gap-3 mb-4">
                  <Database className="h-5 w-5 text-primary" />
                  <span className="font-medium">{t("admin.systemAnalytics.dbSize")}</span>
                </div>
                <p className="text-3xl font-bold">{systemAnalytics?.databaseSize || "N/A"}</p>
                <p className="text-sm text-muted-foreground">PostgreSQL</p>
              </div>
              <div className="p-4 border rounded-lg">
                <div className="flex items-center gap-3 mb-4">
                  <HardDrive className="h-5 w-5 text-primary" />
                  <span className="font-medium">{t("admin.systemAnalytics.totalTransactions")}</span>
                </div>
                <p className="text-3xl font-bold">{systemAnalytics?.totalTransactions?.toLocaleString() || 0}</p>
                <p className="text-sm text-muted-foreground">{t("admin.systemAnalytics.allTime")}</p>
              </div>
              <div className="p-4 border rounded-lg">
                <div className="flex items-center gap-3 mb-4">
                  <Cpu className="h-5 w-5 text-primary" />
                  <span className="font-medium">{t("admin.systemAnalytics.totalGoals")}</span>
                </div>
                <p className="text-3xl font-bold">{systemAnalytics?.totalGoals?.toLocaleString() || 0}</p>
                <p className="text-sm text-muted-foreground">{t("admin.systemAnalytics.activeGoals")}</p>
              </div>
            </div>
          </Card>
        </TabsContent>
      </Tabs>
    </PageContainer>
  );
}
