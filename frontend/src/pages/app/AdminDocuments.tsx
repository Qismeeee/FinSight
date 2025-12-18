import { useState } from "react";
import { PageContainer } from "@/components/layout/PageContainer";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  FileText,
  Upload,
  FolderOpen,
  Trash2,
  RefreshCw,
  Loader2,
  Database,
  HardDrive,
  CheckCircle,
  AlertCircle,
} from "lucide-react";
import { useTranslation } from "@/i18n";
import {
  getRagStats,
  ingestDirectory,
  uploadDocuments,
  clearRag,
  type RagStats,
} from "@/services/adminService";

export default function AdminDocuments() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const [directory, setDirectory] = useState("/app/uploads/docs");
  const [isIngesting, setIsIngesting] = useState(false);
  const [ingestProgress, setIngestProgress] = useState(0);

  const {
    data: ragStats,
    isLoading: statsLoading,
    error: statsError,
    refetch: refetchStats,
  } = useQuery({
    queryKey: ["ragStats"],
    queryFn: getRagStats,
    refetchInterval: isIngesting ? 2000 : false,
  });

  const ingestMutation = useMutation({
    mutationFn: ingestDirectory,
    onMutate: () => {
      setIsIngesting(true);
      setIngestProgress(10);
    },
    onSuccess: (data) => {
      setIngestProgress(100);
      toast.success(
        t("admin.documents.ingestSuccess", {
          docs: data.documents_processed || 0,
          chunks: data.chunks_created || 0,
        })
      );
      queryClient.invalidateQueries({ queryKey: ["ragStats"] });
      setTimeout(() => {
        setIsIngesting(false);
        setIngestProgress(0);
      }, 1000);
    },
    onError: (error: Error) => {
      setIsIngesting(false);
      setIngestProgress(0);
      toast.error(t("admin.documents.ingestError", { error: error.message }));
    },
  });

  const clearMutation = useMutation({
    mutationFn: clearRag,
    onSuccess: () => {
      toast.success(t("admin.documents.clearSuccess"));
      queryClient.invalidateQueries({ queryKey: ["ragStats"] });
    },
    onError: (error: Error) => {
      toast.error(t("admin.documents.clearError", { error: error.message }));
    },
  });

  const handleIngest = () => {
    if (!directory.trim()) {
      toast.error(t("admin.documents.directoryRequired"));
      return;
    }
    ingestMutation.mutate(directory);
  };

  const handleFileUpload = async (
    event: React.ChangeEvent<HTMLInputElement>
  ) => {
    const files = event.target.files;
    if (!files || files.length === 0) return;

    setIsIngesting(true);
    setIngestProgress(20);

    try {
      const result = await uploadDocuments(files);
      setIngestProgress(100);
      toast.success(t("admin.documents.uploadSuccess", { count: files.length }));
      queryClient.invalidateQueries({ queryKey: ["ragStats"] });
    } catch (error) {
      toast.error(t("admin.documents.uploadError", { error: (error as Error).message }));
    } finally {
      setTimeout(() => {
        setIsIngesting(false);
        setIngestProgress(0);
      }, 1000);
      event.target.value = "";
    }
  };

  if (statsLoading) {
    return (
      <PageContainer
        title={t("admin.documents.title")}
        description={t("admin.documents.description")}
      >
        <div className="flex items-center justify-center h-64">
          <Loader2 className="h-8 w-8 animate-spin text-primary" />
        </div>
      </PageContainer>
    );
  }

  return (
    <PageContainer
      title={t("admin.documents.title")}
      description={t("admin.documents.description")}
      action={
        <Button
          variant="outline"
          size="sm"
          onClick={() => refetchStats()}
          disabled={statsLoading}
        >
          <RefreshCw
            className={`h-4 w-4 mr-2 ${statsLoading ? "animate-spin" : ""}`}
          />
          {t("common.refresh")}
        </Button>
      }
    >
      <div className="space-y-6">
        {/* Stats Overview */}
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium">
                {t("admin.documents.systemStatus")}
              </CardTitle>
              {ragStats?.status === "healthy" ? (
                <CheckCircle className="h-4 w-4 text-success" />
              ) : (
                <AlertCircle className="h-4 w-4 text-destructive" />
              )}
            </CardHeader>
            <CardContent>
              <div
                className={`text-2xl font-bold ${
                  ragStats?.status === "healthy"
                    ? "text-success"
                    : "text-destructive"
                }`}
              >
                {ragStats?.status === "healthy" ? t("common.healthy") : t("common.error")}
              </div>
              <p className="text-xs text-muted-foreground mt-1">
                {ragStats?.vector_store_type || "N/A"}
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium">{t("admin.documents.totalDocs")}</CardTitle>
              <FileText className="h-4 w-4 text-primary" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">
                {ragStats?.total_documents || 0}
              </div>
              <p className="text-xs text-muted-foreground mt-1">
                {t("admin.documents.indexedDocs")}
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium">{t("admin.documents.totalChunks")}</CardTitle>
              <Database className="h-4 w-4 text-primary" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">
                {ragStats?.total_chunks || 0}
              </div>
              <p className="text-xs text-muted-foreground mt-1">
                {t("admin.documents.textChunks")}
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium">
                {t("admin.documents.embeddingModel")}
              </CardTitle>
              <HardDrive className="h-4 w-4 text-primary" />
            </CardHeader>
            <CardContent>
              <div className="text-lg font-bold truncate">
                {ragStats?.embedding_model || "N/A"}
              </div>
              <p className="text-xs text-muted-foreground mt-1">
                {t("admin.documents.activeModel")}
              </p>
            </CardContent>
          </Card>
        </div>

        {/* Ingestion Progress */}
        {isIngesting && (
          <Card>
            <CardHeader>
              <CardTitle className="text-sm font-medium flex items-center gap-2">
                <Loader2 className="h-4 w-4 animate-spin" />
                {t("admin.documents.processing")}
              </CardTitle>
            </CardHeader>
            <CardContent>
              <Progress value={ingestProgress} className="h-2" />
              <p className="text-xs text-muted-foreground mt-2">
                {ingestProgress}% {t("common.complete")}
              </p>
            </CardContent>
          </Card>
        )}

        {/* File Upload */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Upload className="h-5 w-5" />
              {t("admin.documents.uploadPdf")}
            </CardTitle>
            <CardDescription>
              {t("admin.documents.uploadDescription")}
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="flex items-center gap-4">
              <Input
                type="file"
                accept=".pdf"
                multiple
                onChange={handleFileUpload}
                disabled={isIngesting}
                className="file:mr-4 file:py-2 file:px-4 file:rounded-md file:border-0 file:text-sm file:font-medium file:bg-primary file:text-primary-foreground hover:file:bg-primary/90"
              />
            </div>
            <p className="text-xs text-muted-foreground mt-2">
              {t("admin.documents.uploadHint")}
            </p>
          </CardContent>
        </Card>

        {/* Directory Ingestion */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <FolderOpen className="h-5 w-5" />
              {t("admin.documents.ingestDirectory")}
            </CardTitle>
            <CardDescription>
              {t("admin.documents.ingestDescription")}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex items-center gap-4">
              <Input
                placeholder={t("admin.documents.directoryPlaceholder")}
                value={directory}
                onChange={(e) => setDirectory(e.target.value)}
                disabled={isIngesting}
                className="flex-1"
              />
              <Button
                onClick={handleIngest}
                disabled={isIngesting || !directory.trim()}
              >
                {isIngesting ? (
                  <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                ) : (
                  <FolderOpen className="h-4 w-4 mr-2" />
                )}
                {t("admin.documents.ingestBtn")}
              </Button>
            </div>
            <p className="text-xs text-muted-foreground">
              {t("admin.documents.defaultPath")}
            </p>
          </CardContent>
        </Card>

        {/* Danger Zone */}
        <Card className="border-destructive/50">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-destructive">
              <Trash2 className="h-5 w-5" />
              {t("admin.documents.dangerZone")}
            </CardTitle>
            <CardDescription>
              {t("admin.documents.dangerDescription")}
            </CardDescription>
          </CardHeader>
          <CardContent>
            <AlertDialog>
              <AlertDialogTrigger asChild>
                <Button
                  variant="destructive"
                  disabled={clearMutation.isPending}
                >
                  {clearMutation.isPending ? (
                    <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                  ) : (
                    <Trash2 className="h-4 w-4 mr-2" />
                  )}
                  {t("admin.documents.clearAllBtn")}
                </Button>
              </AlertDialogTrigger>
              <AlertDialogContent>
                <AlertDialogHeader>
                  <AlertDialogTitle>{t("admin.documents.clearConfirmTitle")}</AlertDialogTitle>
                  <AlertDialogDescription>
                    {t("admin.documents.clearConfirmDescription")}
                  </AlertDialogDescription>
                </AlertDialogHeader>
                <AlertDialogFooter>
                  <AlertDialogCancel>{t("common.cancel")}</AlertDialogCancel>
                  <AlertDialogAction
                    onClick={() => clearMutation.mutate()}
                    className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
                  >
                    {t("admin.documents.clearAllConfirm")}
                  </AlertDialogAction>
                </AlertDialogFooter>
              </AlertDialogContent>
            </AlertDialog>
          </CardContent>
        </Card>

        {/* Error Display */}
        {statsError && (
          <Card className="border-destructive/50 bg-destructive/5">
            <CardContent className="pt-6">
              <div className="flex items-center gap-2 text-destructive">
                <AlertCircle className="h-5 w-5" />
                <span>
                  {t("admin.documents.connectionError", { error: (statsError as Error).message })}
                </span>
              </div>
            </CardContent>
          </Card>
        )}
      </div>
    </PageContainer>
  );
}
