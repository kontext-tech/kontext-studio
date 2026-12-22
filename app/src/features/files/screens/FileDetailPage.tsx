import PageHeader from "@/components/common/PageHeader";
import PageContainer from "@/components/layout/SeoPageContainer";
import { useApiErrorHandler } from "@/hooks/useApiErrorHandler";
import { useChartDocument } from "@/hooks/useChartDocument";
import { useFileResource } from "@/hooks/useFileResource";
import { useRoute } from "@/hooks/useRoute";
import { RouteNames } from "@/types";
import { AccessDeniedAlert } from "@kontext-tech/auth";
import { ChartDocumentView } from "@kontext-tech/chart";
import {
   FileActions,
   FileDetailView,
   ImagePreviewModal,
   fileKeys,
   useFileService,
   useFileWorkflow,
   useInlineDataFile
} from "@kontext-tech/file";
import { useUser } from "@kontext-tech/identity";
import { useProject } from "@kontext-tech/project";
import { DataTablePreview } from "@kontext-tech/query";
import {
   FileFormatType,
   type FileModel,
   type ProjectModel
} from "@kontext-tech/schema";
import { LoadingSpinner, useUiApp } from "@kontext-tech/ui";
import { useQueryClient } from "@tanstack/react-query";
import { Alert, Empty, Flex } from "antd";
import { useCallback, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";

interface FileDetailContentProps {
   project: ProjectModel;
   fileId: string;
   file: FileModel;
}

const ChartFileDetail = ({ project, fileId, file }: FileDetailContentProps) => {
   const navigate = useNavigate();
   const { getFilesOverviewPath } = useRoute();
   const {
      chart,
      isLoading,
      isSaving,
      error,
      remoteTable,
      isRemoteDataLoading,
      remoteDataError,
      handleSave,
      invalidateChartData,
      fileWorkflow
   } = useChartDocument({ fileId, projectId: project.id });
   const { downloadFile, deleteFile } = fileWorkflow;

   const handleRename = async (newName: string) => {
      if (!chart) return;
      await handleSave({ ...chart, name: newName });
   };

   const handleDelete = async (fileToDelete: FileModel) => {
      if (await deleteFile(fileToDelete)) {
         navigate(getFilesOverviewPath(project));
      }
   };

   if (isLoading) {
      return <LoadingSpinner />;
   }

   if (error) {
      return (
         <PageContainer
            title="Chart Error"
            project={project}
            routeName={RouteNames.PROJECT_FILE_DETAIL}
         >
            <Alert title={error} type="error" showIcon />
         </PageContainer>
      );
   }

   if (!chart) {
      return (
         <PageContainer
            title="Chart Not Found"
            project={project}
            routeName={RouteNames.PROJECT_FILE_DETAIL}
         >
            <Empty description="The requested chart could not be found." />
         </PageContainer>
      );
   }

   return (
      <PageContainer
         title={chart.name}
         description={`Visualize and analyze ${chart.name}.`}
         project={project}
         routeName={RouteNames.PROJECT_FILE_DETAIL}
         type="website"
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
            <PageHeader
               variant="application"
               title={chart.name}
               onSaveTitle={handleRename}
               isSaving={isSaving}
               isTitleEditable={true}
               actions={
                  <FileActions
                     file={file}
                     onDownload={downloadFile}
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

const DataTableFileDetail = ({
   project,
   fileId,
   file
}: FileDetailContentProps) => {
   const apiErrorHandler = useApiErrorHandler();
   const navigate = useNavigate();
   const { getFilesOverviewPath } = useRoute();
   const queryClient = useQueryClient();
   const [nameOverride, setNameOverride] = useState<string | null>(null);
   const [isSaving, setIsSaving] = useState(false);

   const { updateFile, downloadFile, deleteFile } = useFileWorkflow({
      projectId: project.id
   });

   const {
      table,
      inlineData,
      isLoading: isDataLoading,
      error: dataError
   } = useInlineDataFile(fileId, project.id, apiErrorHandler);

   const title = nameOverride ?? file.name ?? "Data Table Details";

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

   if (dataError) {
      return (
         <PageContainer
            title="Data Table"
            project={project}
            routeName={RouteNames.PROJECT_FILE_DETAIL}
            type="website"
            fluid
            showPageTitle={false}
         >
            <div style={{ padding: "24px" }}>
               <Alert
                  title="Error"
                  description={dataError.message || "Failed to load data table"}
                  type="error"
                  showIcon
               />
            </div>
         </PageContainer>
      );
   }

   if (isDataLoading && !table) {
      return <LoadingSpinner />;
   }

   return (
      <PageContainer
         title="Data Table"
         description="Explore and preview the data table."
         project={project}
         routeName={RouteNames.PROJECT_FILE_DETAIL}
         type="website"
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
            <PageHeader
               variant="application"
               title={title}
               onSaveTitle={handleRename}
               isSaving={isSaving}
               isTitleEditable={true}
               actions={
                  <FileActions
                     file={{ ...file, name: title }}
                     onDownload={downloadFile}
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
               <div style={{ width: "100%", maxWidth: 1200, padding: "24px" }}>
                  {inlineData ? (
                     <DataTablePreview
                        data={inlineData}
                        projectId={project.id}
                        fileId={fileId}
                        onRefreshed={handleRefreshed}
                     />
                  ) : (
                     <Empty description="No compatible data found in this file." />
                  )}
               </div>
            </div>
         </div>
      </PageContainer>
   );
};

const FileDetailPage = () => {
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
   const error = fileError ? fileError.message || "Failed to load file" : null;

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
            message.success("File renamed successfully");
         } else {
            message.error("Failed to rename file");
         }
      } catch (err) {
         console.error("Error renaming file:", err);
         message.error("Error renaming file");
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
            title="File Error"
            routeName={RouteNames.PROJECT_FILE_DETAIL}
            project={currentProject}
         >
            <Flex justify="center" align="center" style={{ minHeight: "50vh" }}>
               <Alert title="Error" description={error} type="error" showIcon />
            </Flex>
         </PageContainer>
      );
   }

   if (!file) {
      return (
         <PageContainer
            title="File Not Found"
            routeName={RouteNames.PROJECT_FILE_DETAIL}
            project={currentProject}
         >
            <Flex justify="center" align="center" style={{ minHeight: "50vh" }}>
               <AccessDeniedAlert
                  title="File Not Found"
                  description="The requested file could not be found."
                  status="404"
               />
            </Flex>
         </PageContainer>
      );
   }

   if (file.fileType === FileFormatType.Chart) {
      return (
         <ChartFileDetail
            project={currentProject}
            fileId={fileId}
            file={file}
         />
      );
   }

   if (file.fileType === FileFormatType.DataTable) {
      return (
         <DataTableFileDetail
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
            <PageHeader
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
