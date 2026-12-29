import PageContainer from "@/components/layout/PageContainer";
import { useChartDocument } from "@/hooks/useChartDocument";
import { useRoute } from "@/hooks/useRoute";
import { RouteNames } from "@/types";
import { ChartDocumentView } from "@kontext-tech/chart";
import { FileActions } from "@kontext-tech/file";
import { useTranslation } from "@kontext-tech/i18n";
import { PageHeaderBase } from "@kontext-tech/layout";
import type { FileModel, ProjectModel } from "@kontext-tech/schema";
import { LoadingSpinner } from "@kontext-tech/ui";
import { Alert, Button, Empty } from "antd";
import { useNavigate } from "react-router-dom";

interface ChartFilePanelProps {
   mode: "file" | "artifact";
   project: ProjectModel;
   fileId: string;
   file?: FileModel;
   artifactTitle?: string;
   readonly?: boolean;
   onTitleChange?: (title: string) => void;
   refreshToken?: number;
   suppressSameContentReload?: boolean;
}

const CenteredSpinner = () => (
   <div
      style={{
         display: "flex",
         justifyContent: "center",
         alignItems: "center",
         height: "400px"
      }}
   >
      <LoadingSpinner size="large" />
   </div>
);

/**
 * Single chart-document surface shared by the file-detail page and the chat
 * artifact viewer. `mode="file"` wraps the chart in the full page chrome;
 * `mode="artifact"` renders the bare content for the artifacts sidebar.
 */
const ChartFilePanel = ({
   mode,
   project,
   fileId,
   file,
   artifactTitle,
   readonly = false,
   onTitleChange,
   refreshToken,
   suppressSameContentReload
}: ChartFilePanelProps) => {
   const { t } = useTranslation("files");
   const navigate = useNavigate();
   const { getFilesOverviewPath } = useRoute();
   const {
      chart,
      isLoading,
      isSaving,
      error,
      setIsLoading,
      remoteTable,
      isRemoteDataLoading,
      remoteDataError,
      handleSave,
      invalidateChartData,
      fileWorkflow
   } = useChartDocument({
      fileId,
      projectId: project.id,
      fallbackTitle:
         mode === "artifact" ? (artifactTitle ?? fileId) : undefined,
      onTitleChange: mode === "artifact" ? onTitleChange : undefined,
      refreshToken: refreshToken ?? 0,
      suppressSameContentReload:
         mode === "artifact" ? suppressSameContentReload : false
   });

   const handleRename = async (newName: string) => {
      if (!chart) return;
      await handleSave({ ...chart, name: newName });
   };

   const handleDelete = async (fileToDelete: FileModel) => {
      if (await fileWorkflow.deleteFile(fileToDelete)) {
         navigate(getFilesOverviewPath(project));
      }
   };

   if (mode === "artifact") {
      if (isLoading) {
         return <CenteredSpinner />;
      }
      if (error) {
         return (
            <Alert
               title={t("chartFilePanel.errorLoading")}
               description={error}
               type="error"
               showIcon
               style={{ margin: "16px" }}
               action={
                  <Button size="small" onClick={() => setIsLoading(true)}>
                     {t("chartFilePanel.retry")}
                  </Button>
               }
            />
         );
      }
      if (!chart) {
         return (
            <div style={{ padding: "16px" }}>
               <Empty description={t("chartFilePanel.chartNotFound")} />
            </div>
         );
      }
      return (
         <ChartDocumentView
            chart={chart}
            remoteTable={remoteTable}
            isRemoteDataLoading={isRemoteDataLoading}
            remoteDataError={remoteDataError}
            readonly={readonly}
            canEdit={!readonly}
            onSave={handleSave}
            isSaving={isSaving}
            projectId={project.id}
            onDataRefreshed={invalidateChartData}
         />
      );
   }

   if (isLoading) {
      return <LoadingSpinner />;
   }
   if (error) {
      return (
         <PageContainer
            title={t("chartFilePanel.chartError")}
            project={project}
            routeName={RouteNames.PROJECT_FILE_DETAIL}
         >
            <Alert title={error} type="error" showIcon />
         </PageContainer>
      );
   }
   if (!chart || !file) {
      return (
         <PageContainer
            title={t("chartFilePanel.chartNotFoundTitle")}
            project={project}
            routeName={RouteNames.PROJECT_FILE_DETAIL}
         >
            <Empty description={t("chartFilePanel.chartNotFoundDescription")} />
         </PageContainer>
      );
   }

   return (
      <PageContainer
         title={chart.name}
         description={t("chartFilePanel.description", { name: chart.name })}
         project={project}
         routeName={RouteNames.PROJECT_FILE_DETAIL}
         fluid
         showPageTitle={false}
         style={{ height: "100%" }}
      >
         <div
            style={{
               display: "flex",
               flexDirection: "column",
               flex: 1,
               overflow: "hidden",
               minHeight: 0
            }}
         >
            <PageHeaderBase
               variant="application"
               title={chart.name}
               onSaveTitle={handleRename}
               isSaving={isSaving}
               isTitleEditable={true}
               actions={
                  <FileActions
                     file={file}
                     onDownload={fileWorkflow.downloadFile}
                     onDelete={handleDelete}
                     showDelete
                  />
               }
            />
            <div
               style={{
                  flex: 1,
                  overflow: "auto",
                  display: "flex",
                  justifyContent: "center"
               }}
            >
               <div
                  style={{ width: "100%", maxWidth: 1200, padding: "0 24px" }}
               >
                  <ChartDocumentView
                     chart={chart}
                     remoteTable={remoteTable}
                     isRemoteDataLoading={isRemoteDataLoading}
                     remoteDataError={remoteDataError}
                     canEdit
                     onSave={handleSave}
                     isSaving={isSaving}
                     projectId={project.id}
                     onDataRefreshed={invalidateChartData}
                  />
               </div>
            </div>
         </div>
      </PageContainer>
   );
};

export default ChartFilePanel;
