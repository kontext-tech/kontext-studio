import PageContainer from "@/components/layout/PageContainer";
import { useApiErrorHandler } from "@/hooks/useApiErrorHandler";
import { useRoute } from "@/hooks/useRoute";
import { RouteNames } from "@/types";
import {
   FileActions,
   fileKeys,
   useFileWorkflow,
   useInlineDataFile
} from "@kontext-tech/file";
import { PageHeaderBase } from "@kontext-tech/layout";
import { useTranslation } from "@kontext-tech/i18n";
import { DataTablePreview } from "@kontext-tech/query";
import type { FileModel, ProjectModel } from "@kontext-tech/schema";
import { LoadingSpinner } from "@kontext-tech/ui";
import { useQueryClient } from "@tanstack/react-query";
import { Alert, Empty } from "antd";
import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

interface DataTableFilePanelProps {
   mode: "file" | "artifact";
   project: ProjectModel;
   fileId: string;
   file?: FileModel;
   artifactTitle?: string;
   onTitleChange?: (title: string) => void;
}

/**
 * Single data-table surface shared by the file-detail page and the chat
 * artifact viewer.
 */
const DataTableFilePanel = ({
   mode,
   project,
   fileId,
   file,
   artifactTitle,
   onTitleChange
}: DataTableFilePanelProps) => {
   const { t } = useTranslation("files");
   const apiErrorHandler = useApiErrorHandler();
   const navigate = useNavigate();
   const { getFilesOverviewPath } = useRoute();
   const queryClient = useQueryClient();
   const [nameOverride, setNameOverride] = useState<string | null>(null);
   const [isSaving, setIsSaving] = useState(false);

   const { updateFile, downloadFile, deleteFile } = useFileWorkflow({
      projectId: project.id
   });
   const { table, inlineData, isLoading, error } = useInlineDataFile(
      fileId,
      project.id,
      apiErrorHandler
   );

   const handleRefreshed = useCallback(async () => {
      await Promise.all([
         queryClient.invalidateQueries({
            queryKey: fileKeys.inlineDataFile(fileId, project.id)
         }),
         queryClient.invalidateQueries({
            queryKey: fileKeys.fileResource(fileId, project.id)
         })
      ]);
   }, [fileId, project.id, queryClient]);

   useEffect(() => {
      if (mode !== "artifact" || !onTitleChange) {
         return;
      }
      const dataTableTitle = inlineData?.title;
      const isContentGeneric =
         !dataTableTitle ||
         dataTableTitle === "Data Table" ||
         dataTableTitle === "query-result";
      const isArtifactGeneric =
         !artifactTitle ||
         artifactTitle === "Data Table" ||
         artifactTitle === "query-result";

      if (!isContentGeneric) {
         onTitleChange(dataTableTitle);
      } else if (!isArtifactGeneric) {
         onTitleChange(artifactTitle);
      }
   }, [inlineData?.title, artifactTitle, onTitleChange, mode]);

   const handleRename = async (newName: string) => {
      setIsSaving(true);
      const result = await updateFile({ fileId, name: newName });
      if (result.success) {
         setNameOverride(newName);
      }
      setIsSaving(false);
   };

   const handleDelete = async (fileToDelete: FileModel) => {
      if (await deleteFile(fileToDelete)) {
         navigate(getFilesOverviewPath(project));
      }
   };

   if (mode === "artifact") {
      if (isLoading) {
         return <LoadingSpinner />;
      }
      if (error) {
         return (
            <div style={{ padding: "12px" }}>
               <Alert
                  title={t("dataTableFilePanel.error")}
                  description={error.message || String(error)}
                  type="error"
                  showIcon
               />
            </div>
         );
      }
      if (!inlineData || !inlineData.table) {
         return (
            <div style={{ padding: "12px" }}>
               <Empty description={t("dataTableFilePanel.noTableData")} />
            </div>
         );
      }
      return (
         <DataTablePreview
            data={inlineData}
            compact
            projectId={project.id}
            fileId={fileId}
            onRefreshed={handleRefreshed}
         />
      );
   }

   const title =
      nameOverride ?? file?.name ?? t("dataTableFilePanel.dataTableDetails");

   if (error) {
      return (
         <PageContainer
            title={t("dataTableFilePanel.dataTable")}
            project={project}
            routeName={RouteNames.PROJECT_FILE_DETAIL}
            fluid
            showPageTitle={false}
         >
            <div style={{ padding: "24px" }}>
               <Alert
                  title={t("dataTableFilePanel.error")}
                  description={
                     error.message || t("dataTableFilePanel.failedLoad")
                  }
                  type="error"
                  showIcon
               />
            </div>
         </PageContainer>
      );
   }

   if (isLoading && !table) {
      return <LoadingSpinner />;
   }

   return (
      <PageContainer
         title={t("dataTableFilePanel.dataTable")}
         description={t("dataTableFilePanel.readOnlyDescription")}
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
               minHeight: 0,
               height: "100%"
            }}
         >
            <PageHeaderBase
               variant="application"
               title={title}
               onSaveTitle={handleRename}
               isSaving={isSaving}
               isTitleEditable={true}
               actions={
                  file ? (
                     <FileActions
                        file={{ ...file, name: title }}
                        onDownload={downloadFile}
                        onDelete={handleDelete}
                        showDelete
                     />
                  ) : undefined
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
               <div style={{ width: "100%", maxWidth: 1200, padding: "24px" }}>
                  {inlineData ? (
                     <DataTablePreview
                        data={inlineData}
                        projectId={project.id}
                        fileId={fileId}
                        onRefreshed={handleRefreshed}
                     />
                  ) : (
                     <Empty
                        description={t("dataTableFilePanel.noCompatibleData")}
                     />
                  )}
               </div>
            </div>
         </div>
      </PageContainer>
   );
};

export default DataTableFilePanel;
