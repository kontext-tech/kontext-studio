import { useApiErrorHandler } from "@/hooks/useApiErrorHandler";
import { useProjectTriggerActorRenderer } from "@/features/projects/hooks/useProjectTriggerActorRenderer";
import { useNotebookHostBindings } from "@/hooks/useNotebookHostBindings";
import {
   ArtifactsSidebar,
   useChatSessionStore,
   useChatSessionStoreApi,
   type ChatArtifactRenderParams
} from "@kontext-tech/chat";
import { ImageViewer } from "@kontext-tech/file";
import { JobRunDetailsDrawerHost } from "@kontext-tech/job";
import { NotebookViewer } from "@kontext-tech/notebook";
import { useProject } from "@kontext-tech/project";
import type { Artifact } from "@kontext-tech/schema";
import { ArtifactType } from "@kontext-tech/schema";
import { useTranslation } from "@kontext-tech/i18n";
import { useUiFeedback } from "@kontext-tech/ui";
import { Card, Typography } from "antd";
import React from "react";
import ChartFilePanel from "@/features/files/components/ChartFilePanel";
import DataTableFilePanel from "@/features/files/components/DataTableFilePanel";

const { Text } = Typography;

interface ProjectChatArtifactsPanelProps {
   artifacts: Artifact[];
   onClose?: () => void;
   onRemoveArtifact?: (artifactId: string) => void;
}

const ProjectChatArtifactsPanel: React.FC<ProjectChatArtifactsPanelProps> = ({
   artifacts,
   onClose,
   onRemoveArtifact
}) => {
   const { currentProject } = useProject();
   const apiErrorHandler = useApiErrorHandler();
   const artifactRuntimeById = useChatSessionStore(
      (state) => state.artifactRuntimeById
   );
   const chatSession = useChatSessionStore((state) => state.chatSession);
   const chatSessionStoreApi = useChatSessionStoreApi();
   // Memoize the chat scope: it feeds a useMemo in useNotebookHostBindings, so
   // an inline object here would rebuild `executionEngine` on every render and
   // force the notebook's block portals to re-render.
   const chatScope = React.useMemo(
      () =>
         chatSession
            ? {
                 chatSessionId: chatSession.id,
                 querySessionId: chatSession.querySessionId,
                 defaultCatalogConnectionId:
                    chatSession.defaultCatalogConnectionId,
                 defaultNamespace: chatSession.defaultNamespace,
                 defaultEntityId: chatSession.defaultEntityId
              }
            : undefined,
      [chatSession]
   );
   const { fileSystem, executionEngine } = useNotebookHostBindings(
      currentProject?.id ?? "",
      apiErrorHandler,
      chatScope,
      chatSessionStoreApi
   );
   const ui = useUiFeedback();
   const { t } = useTranslation("chat");
   const renderTriggerActor = useProjectTriggerActorRenderer();
   const [viewExecutionRunId, setViewExecutionRunId] = React.useState<
      string | null
   >(null);
   const renderArtifactContent = React.useCallback(
      ({ artifact, onTitleChange }: ChatArtifactRenderParams) => {
         const runtimeState = artifactRuntimeById[artifact.artifactId];

         switch (artifact.artifactType) {
            case ArtifactType.Notebook:
               if (!currentProject?.id) {
                  return (
                     <Card size="small">
                        {t("artifactsPanel.projectContextUnavailable")}
                     </Card>
                  );
               }

               return (
                  <NotebookViewer
                     artifact={artifact}
                     projectId={currentProject.id}
                     projectCode={currentProject.projectCode}
                     onViewExecutionRun={setViewExecutionRunId}
                     fileSystem={fileSystem}
                     executionEngine={executionEngine}
                     readonly={false}
                     onTitleChange={onTitleChange}
                     streamingActions={runtimeState?.pendingActions}
                     refreshToken={runtimeState?.refreshToken}
                  />
               );
            case ArtifactType.Chart:
               if (!currentProject?.id) {
                  return (
                     <Card size="small">
                        {t("artifactsPanel.projectContextUnavailable")}
                     </Card>
                  );
               }
               return (
                  <ChartFilePanel
                     mode="artifact"
                     project={currentProject}
                     fileId={artifact.artifactId}
                     artifactTitle={artifact.title}
                     readonly={false}
                     onTitleChange={onTitleChange}
                     refreshToken={runtimeState?.refreshToken}
                     suppressSameContentReload
                  />
               );
            case ArtifactType.DataTable:
               if (!currentProject?.id) {
                  return (
                     <Card size="small">
                        {t("artifactsPanel.projectContextUnavailable")}
                     </Card>
                  );
               }
               return (
                  <DataTableFilePanel
                     mode="artifact"
                     project={currentProject}
                     fileId={artifact.artifactId}
                     artifactTitle={artifact.title}
                     onTitleChange={onTitleChange}
                  />
               );
            case ArtifactType.Image:
               if (!currentProject?.id) {
                  return (
                     <Card size="small">
                        {t("artifactsPanel.projectContextUnavailable")}
                     </Card>
                  );
               }

               return (
                  <ImageViewer
                     artifact={artifact}
                     projectId={currentProject.id}
                  />
               );
            default:
               return (
                  <Card size="small">
                     <Text type="secondary">
                        {t("artifactsPanel.unknownArtifactType")}
                     </Text>
                  </Card>
               );
         }
      },
      [artifactRuntimeById, currentProject, executionEngine, fileSystem, t]
   );

   return (
      <>
         <ArtifactsSidebar
            artifacts={artifacts}
            renderArtifactContent={renderArtifactContent}
            onClose={onClose}
            onRemoveArtifact={onRemoveArtifact}
         />
         {currentProject?.id ? (
            <JobRunDetailsDrawerHost
               projectId={currentProject.id}
               runId={viewExecutionRunId}
               onClose={() => setViewExecutionRunId(null)}
               ui={ui}
               errorHandler={apiErrorHandler}
               renderTriggerActor={renderTriggerActor}
            />
         ) : null}
      </>
   );
};

export default ProjectChatArtifactsPanel;
