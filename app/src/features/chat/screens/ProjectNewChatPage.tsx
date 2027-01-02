import PageContainer from "@/components/layout/PageContainer";
import ChatSessionComposerControls from "@/features/chat/components/ChatSessionComposerControls";
import ProjectChatInputArea from "@/features/chat/components/ProjectChatInputArea";
import {
   type ChatAttachmentDeps,
   useChatAttachmentPreparation
} from "@/features/chat/hooks/useChatAttachmentPreparation";
import { useProjectDataSummary } from "@/features/projects/hooks/useProjectDataSummary";
import { useApiErrorHandler } from "@/hooks/useApiErrorHandler";
import { useRoute } from "@/hooks/useRoute";
import { RouteNames } from "@/types";
import { FileCard } from "@ant-design/x";
import { useModelSelections } from "@kontext-tech/account";
import {
   buildSeedSessionTitle,
   useChat,
   useChatSessionStore
} from "@kontext-tech/chat";
import { PlusOutlined } from "@kontext-tech/icons";
import { useTranslation } from "@kontext-tech/i18n";
import { useProject } from "@kontext-tech/project";
import type { ProjectModel } from "@kontext-tech/schema";
import { LoadingSpinner } from "@kontext-tech/ui";
import { Alert, Button, Flex, Layout, theme, Typography } from "antd";
import { useEffect, type CSSProperties } from "react";
import { useNavigate } from "react-router-dom";

const { Content } = Layout;
const { useToken } = theme;

interface ProjectNewChatContentProps {
   project: ProjectModel;
}

const ProjectNewChatContent = ({ project }: ProjectNewChatContentProps) => {
   const { token } = useToken();
   const { t } = useTranslation("chat");
   const { getRoutePath, getProjectCatalogsPath } = useRoute();
   const navigate = useNavigate();
   const apiErrorHandler = useApiErrorHandler();

   const gradientStyle = {
      ["--gradient-start"]: token.colorPrimary,
      ["--gradient-end"]: token.colorInfo
   } as CSSProperties;

   const selectedModelSelectionId = useChatSessionStore(
      (state) => state.modelSelectionId
   );
   const setSelectedModelSelectionId = useChatSessionStore(
      (state) => state.setModelSelectionId
   );

   const { data: modelSelections = [] } = useModelSelections(apiErrorHandler);

   const requestPythonExecutionApproval = useChatSessionStore(
      (state) => state.requestPythonExecutionApproval
   );
   const chat = useChat(project, {
      requestPythonExecutionApproval,
      errorHandler: apiErrorHandler
   });
   const {
      sendMessage,
      isAvailable,
      chatSession,
      createChatSession,
      deleteChatSession,
      error
   } = chat;

   const {
      fileInputRef,
      chatAttachmentAccept,
      hasChatAttachmentSupport,
      areAttachmentsStaged,
      isPreparingAttachments,
      preparationNotice,
      stagedAttachmentCardItems,
      openAttachmentPicker,
      clearStagedAttachments,
      removeStagedAttachment,
      handleAttachmentInputChange,
      startPreparedChatSession,
      chatSessionStoreApi
   } = useChatAttachmentPreparation(project);

   const defaultModelSelection =
      modelSelections.find((model) => model.isDefault) ?? modelSelections[0];

   useEffect(() => {
      if (defaultModelSelection && !selectedModelSelectionId) {
         setSelectedModelSelectionId(defaultModelSelection.selectionId);
      }
   }, [
      defaultModelSelection,
      selectedModelSelectionId,
      setSelectedModelSelectionId
   ]);

   const effectiveModelSelectionId =
      selectedModelSelectionId || defaultModelSelection?.selectionId;
   const attachmentDeps: ChatAttachmentDeps = {
      createSessionFn: (
         sessionName: string,
         modelSelectionId?: string,
         options?: Record<string, unknown>
      ) =>
         createChatSession(
            sessionName,
            modelSelectionId,
            options as Parameters<typeof createChatSession>[2]
         ),
      deleteChatSession,
      clearActiveSession: () =>
         chatSessionStoreApi.getState().clearActiveSession()
   };

   const handleSendMessage = async (
      message: string,
      context?: {
         pythonExecutionApprovalMode?: "always_ask" | "auto_approve";
      }
   ) => {
      if (!isAvailable) {
         return;
      }

      if (!chatSession?.id) {
         const sessionName = buildSeedSessionTitle(message);
         if (areAttachmentsStaged) {
            await startPreparedChatSession(attachmentDeps, {
               sessionName,
               message,
               effectiveModelSelectionId,
               pythonExecutionApprovalMode: context?.pythonExecutionApprovalMode
            });
            return;
         }

         const newSession = await createChatSession(
            sessionName,
            effectiveModelSelectionId,
            context?.pythonExecutionApprovalMode
               ? {
                    pythonExecutionApprovalMode:
                       context.pythonExecutionApprovalMode
                 }
               : undefined
         );

         if (newSession) {
            const path = getRoutePath(
               RouteNames.PROJECT_CHAT_SESSION_DETAIL,
               project,
               {
                  sessionId: newSession.id
               }
            );
            navigate(path, {
               state: {
                  initialMessage: message
               }
            });
         }
         return;
      }

      await sendMessage(message);
   };

   const dataSummary = useProjectDataSummary(project.id);

   const attachmentButtonLabel =
      stagedAttachmentCardItems.length > 0
         ? t("newChat.attachMoreFiles")
         : t("newChat.attachFiles");
   const preparationBanner = isPreparingAttachments ? (
      <Flex align="center" gap={8} style={{ minHeight: 24 }}>
         <LoadingSpinner size="small" />
         <Typography.Text type="secondary">
            {t("newChat.preparingFiles")}
         </Typography.Text>
      </Flex>
   ) : preparationNotice ? (
      <Alert
         type={preparationNotice.type}
         showIcon
         message={preparationNotice.title}
         description={preparationNotice.description}
      />
   ) : null;

   const showSuggestions = !dataSummary.isLoading;
   const suggestionsBlock =
      showSuggestions && !dataSummary.isError && !dataSummary.hasData ? (
         <Alert
            type="info"
            showIcon
            style={{ maxWidth: 720, margin: "20px auto 0" }}
            message={t("newChat.noDataTitle")}
            description={t("newChat.noDataDescription")}
            action={
               <Button
                  size="small"
                  onClick={() => navigate(getProjectCatalogsPath(project))}
               >
                  {t("newChat.addData")}
               </Button>
            }
         />
      ) : null;

   return (
      <>
         <Layout
            style={{
               height: "100%",
               overflow: "hidden",
               background: token.colorBgContainer
            }}
         >
            <Content
               style={{
                  display: "flex",
                  flexDirection: "column",
                  height: "100%",
                  background: token.colorBgContainer
               }}
            >
               <div
                  style={{
                     flex: 1,
                     minHeight: 0,
                     overflowY: "auto",
                     padding: 24
                  }}
               >
                  <div
                     style={{
                        maxWidth: 960,
                        margin: "0 auto",
                        minHeight: "100%",
                        display: "flex",
                        flexDirection: "column",
                        justifyContent: "center"
                     }}
                  >
                     <div
                        style={{
                           maxWidth: 840,
                           margin: "0 auto",
                           width: "100%"
                        }}
                     >
                        <div
                           style={{
                              maxWidth: 720,
                              margin: "0 auto",
                              textAlign: "center"
                           }}
                        >
                           <Typography.Title level={2}>
                              {t("newChat.headingLead")}
                              <span
                                 className="gradient-text"
                                 style={gradientStyle}
                              >
                                 {t("newChat.headingEmphasis")}
                              </span>
                              {t("newChat.headingTrail")}
                           </Typography.Title>
                           <Typography.Paragraph
                              type="secondary"
                              style={{
                                 marginBottom: 12,
                                 fontSize: 15
                              }}
                           >
                              {t("newChat.subtitle")}
                           </Typography.Paragraph>
                        </div>

                        {suggestionsBlock}

                        {error && (
                           <Alert
                              title={t("newChat.unableToStart")}
                              description={error}
                              type="error"
                              showIcon
                              style={{
                                 maxWidth: 880,
                                 margin: "24px auto 0"
                              }}
                           />
                        )}

                        <div style={{ maxWidth: 880, margin: "20px auto 0" }}>
                           <input
                              ref={fileInputRef}
                              type="file"
                              multiple
                              accept={chatAttachmentAccept}
                              style={{ display: "none" }}
                              onChange={handleAttachmentInputChange}
                           />
                           <ProjectChatInputArea
                              chat={chat}
                              modelSelections={modelSelections}
                              modelSelectionId={effectiveModelSelectionId}
                              isBusy={isPreparingAttachments}
                              onSubmitMessage={handleSendMessage}
                              statusBanner={preparationBanner}
                              preSessionLeadingAction={
                                 hasChatAttachmentSupport ? (
                                    <Button
                                       size="small"
                                       type="text"
                                       title={attachmentButtonLabel}
                                       aria-label={t("newChat.attachFiles")}
                                       icon={<PlusOutlined />}
                                       onClick={openAttachmentPicker}
                                       disabled={isPreparingAttachments}
                                    />
                                 ) : (
                                    <Button
                                       size="small"
                                       type="text"
                                       disabled
                                       title={t(
                                          "newChat.attachmentsUnavailable"
                                       )}
                                       aria-label={t("newChat.attachFiles")}
                                       icon={<PlusOutlined />}
                                    />
                                 )
                              }
                              stagedAttachmentTray={({ hasInput }) =>
                                 areAttachmentsStaged ? (
                                    <Flex vertical gap={6}>
                                       <FileCard.List
                                          items={stagedAttachmentCardItems}
                                          size="small"
                                          overflow="wrap"
                                          removable={!isPreparingAttachments}
                                          onRemove={(item) => {
                                             if (typeof item.key === "string") {
                                                removeStagedAttachment(
                                                   item.key
                                                );
                                             }
                                          }}
                                          styles={{
                                             root: {
                                                marginBottom: 0
                                             },
                                             card: {
                                                minWidth: 180,
                                                maxWidth: 240
                                             }
                                          }}
                                       />
                                       {stagedAttachmentCardItems.length > 1 ? (
                                          <Flex justify="flex-end">
                                             <Button
                                                size="small"
                                                type="link"
                                                onClick={clearStagedAttachments}
                                                disabled={
                                                   isPreparingAttachments
                                                }
                                                style={{ paddingInline: 0 }}
                                             >
                                                {t("actions.clearAll")}
                                             </Button>
                                          </Flex>
                                       ) : null}
                                       {!hasInput ? (
                                          <Typography.Text
                                             type="secondary"
                                             style={{ fontSize: 12 }}
                                          >
                                             {t("newChat.addQuestionToSend")}
                                          </Typography.Text>
                                       ) : null}
                                    </Flex>
                                 ) : null
                              }
                              sessionSettingsAccessory={({
                                 disabled,
                                 pythonExecutionApprovalMode,
                                 onPythonExecutionApprovalModeChange
                              }) => (
                                 <ChatSessionComposerControls
                                    disabled={
                                       disabled || isPreparingAttachments
                                    }
                                    pythonExecutionApprovalMode={
                                       pythonExecutionApprovalMode
                                    }
                                    onPythonExecutionApprovalModeChange={
                                       onPythonExecutionApprovalModeChange
                                    }
                                 />
                              )}
                           />
                        </div>
                     </div>
                  </div>
               </div>
            </Content>
         </Layout>
      </>
   );
};

const ProjectNewChatPage = () => {
   const { currentProject } = useProject();
   const { t } = useTranslation("chat");

   if (!currentProject) {
      return null;
   }

   return (
      <PageContainer
         key={`project-new-chat-${currentProject.id}`}
         title={t("newChat.title")}
         routeName={RouteNames.PROJECT}
         project={currentProject}
         showBreadcrumb={false}
         showPageTitle={false}
         fluid={true}
         style={{ height: "100%" }}
      >
         <ProjectNewChatContent project={currentProject} />
      </PageContainer>
   );
};

export default ProjectNewChatPage;
