import PageContainer from "@/components/layout/PageContainer";
import { useApiErrorHandler } from "@/hooks/useApiErrorHandler";
import { useFileResource } from "@/hooks/useFileResource";
import { useRoute } from "@/hooks/useRoute";
import { RouteNames } from "@/types";
import { AccessDeniedAlert } from "@kontext-tech/auth";
import {
   FileActions,
   FileDetailView,
   ImagePreviewModal,
   useFileService,
   useFileWorkflow
} from "@kontext-tech/file";
import { useUser } from "@kontext-tech/identity";
import { useTranslation } from "@kontext-tech/i18n";
import { PageHeaderBase } from "@kontext-tech/layout";
import { useProject } from "@kontext-tech/project";
import { FileFormatType, type FileModel } from "@kontext-tech/schema";
import { LoadingSpinner, useUiApp } from "@kontext-tech/ui";
import { Alert, Flex } from "antd";
import { useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import ChartFilePanel from "../components/ChartFilePanel";
import DataTableFilePanel from "../components/DataTableFilePanel";

const FileDetailPage = () => {
   const { t } = useTranslation("files");
   const { fileId } = useParams<{
      projectCode: string;
      fileId: string;
   }>();
   const { currentProject } = useProject();
   const { isLoading: isUserLoading } = useUser();
   const [fileOverride, setFileOverride] = useState<FileModel | null>(null);
   const [isSaving, setIsSaving] = useState<boolean>(false);
   const [previewVisible, setPreviewVisible] = useState<boolean>(false);

   const navigate = useNavigate();
   const { getFilesOverviewPath } = useRoute();
   const apiErrorHandler = useApiErrorHandler();
   const { message } = useUiApp();

   const fileService = useFileService(apiErrorHandler);

   const {
      data: fetchedFile,
      isLoading: isFileLoading,
      error: fileError
   } = useFileResource(fileId, currentProject?.id, apiErrorHandler);

   // Local override keeps the UI in sync after a rename until the query refetches.
   const file =
      fileOverride?.id === fileId ? fileOverride : (fetchedFile ?? null);
   const error = fileError
      ? fileError.message || t("fileDetail.failedLoad")
      : null;

   const { downloadFile, deleteFile } = useFileWorkflow({
      projectId: currentProject?.id
   });

   const handleRename = async (newName: string) => {
      if (!file || !currentProject) return;

      setIsSaving(true);
      try {
         const result = await fileService.updateFile({
            fileId: file.id!,
            projectId: currentProject.id,
            name: newName
         });

         if (result.succeed) {
            setFileOverride({ ...file, name: newName });
            message.success(t("fileDetail.renamedSuccess"));
         } else {
            message.error(t("fileDetail.renameFailed"));
         }
      } catch (err) {
         console.error("Error renaming file:", err);
         message.error(t("fileDetail.renameError"));
      } finally {
         setIsSaving(false);
      }
   };

   const handlePreview = () => {
      setPreviewVisible(true);
   };

   const handleDelete = async (fileToDelete: FileModel) => {
      const success = await deleteFile(fileToDelete);
      if (success && currentProject) {
         navigate(getFilesOverviewPath(currentProject));
      }
   };

   if (isUserLoading) {
      return <LoadingSpinner />;
   }

   if (!currentProject || !fileId) {
      return null;
   }

   if (isFileLoading) {
      return <LoadingSpinner />;
   }

   if (error) {
      return (
         <PageContainer
            title={t("fileDetail.errorTitle")}
            routeName={RouteNames.PROJECT_FILE_DETAIL}
            project={currentProject}
         >
            <Flex justify="center" align="center" style={{ minHeight: "50vh" }}>
               <Alert
                  title={t("fileDetail.error")}
                  description={error}
                  type="error"
                  showIcon
               />
            </Flex>
         </PageContainer>
      );
   }

   if (!file) {
      return (
         <PageContainer
            title={t("fileDetail.notFoundTitle")}
            routeName={RouteNames.PROJECT_FILE_DETAIL}
            project={currentProject}
         >
            <Flex justify="center" align="center" style={{ minHeight: "50vh" }}>
               <AccessDeniedAlert
                  title={t("fileDetail.notFoundTitle")}
                  description={t("fileDetail.notFoundDescription")}
                  status="404"
               />
            </Flex>
         </PageContainer>
      );
   }

   if (file.fileType === FileFormatType.Chart) {
      return (
         <ChartFilePanel
            mode="file"
            project={currentProject}
            fileId={fileId}
            file={file}
         />
      );
   }

   if (file.fileType === FileFormatType.DataTable) {
      return (
         <DataTableFilePanel
            mode="file"
            project={currentProject}
            fileId={fileId}
            file={file}
         />
      );
   }

   return (
      <PageContainer
         title={`${file.name}`}
         routeName={RouteNames.PROJECT_FILE_DETAIL}
         project={currentProject}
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
               title={file.name}
               onSaveTitle={handleRename}
               isSaving={isSaving}
               isTitleEditable={false}
               actions={
                  <FileActions
                     file={file}
                     onDownload={downloadFile}
                     onPreview={handlePreview}
                     onDelete={handleDelete}
                     showPreview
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
               <div style={{ width: "100%", maxWidth: 1200, padding: "24px" }}>
                  <FileDetailView file={file} />
               </div>
            </div>
            <ImagePreviewModal
               visible={previewVisible}
               resource={file}
               projectId={currentProject.id}
               onClose={() => setPreviewVisible(false)}
            />
         </div>
      </PageContainer>
   );
};

export default FileDetailPage;
