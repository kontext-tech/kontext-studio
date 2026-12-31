import { Sender } from "@ant-design/x";
import { getModelProcessingMeta } from "@kontext-tech/common";
import { useTranslation } from "@kontext-tech/i18n";
import type {
   ModelCatalogEntry,
   PendingPythonExecutionRequest,
   PythonExecutionApprovalMode,
   ProjectModel
} from "@kontext-tech/schema";
import { useUiApp } from "@kontext-tech/ui";
import { CodeOutlined, RobotOutlined } from "@kontext-tech/icons";
import { Button, Checkbox, Dropdown, Flex, theme, Typography } from "antd";
import React, { useCallback, useState } from "react";
import type { PythonExecutionApprovalDecision } from "../types/chat";
import type { ChatNavigationAdapter } from "../types/chatHost";
import { useChat, type UseChatReturn } from "../useChat";
import { useChatSessionStore } from "../stores/chatSessionStore";
import { buildSeedSessionTitle } from "../utils/sessionTitle";

const { useToken } = theme;

export interface ChatInputAreaRenderContext {
   inputValue: string;
   hasInput: boolean;
   sessionId?: string | null;
   isBusy: boolean;
   setInputValue: React.Dispatch<React.SetStateAction<string>>;
}

export interface ChatInputAreaSessionSettingsRenderContext {
   pythonExecutionApprovalMode: PythonExecutionApprovalMode;
   onPythonExecutionApprovalModeChange: (
      mode: PythonExecutionApprovalMode
   ) => Promise<void>;
   disabled: boolean;
}

type ChatInputAreaSlot =
   React.ReactNode | ((context: ChatInputAreaRenderContext) => React.ReactNode);

type ChatInputAreaSessionSettingsSlot =
   | React.ReactNode
   | ((context: ChatInputAreaSessionSettingsRenderContext) => React.ReactNode);

export interface ChatInputAreaProps {
   project: ProjectModel;
   foundationModels?: ModelCatalogEntry[];
   sessionId?: string | null;
   modelSelectionId?: string | undefined;
   showWarning?: boolean;
   onSubmitMessage?: (
      message: string,
      context?: {
         pythonExecutionApprovalMode: PythonExecutionApprovalMode;
      }
   ) => Promise<void>;
   contextAccessory?: React.ReactNode;
   sessionSettingsAccessory?: ChatInputAreaSessionSettingsSlot;
   defaultPythonExecutionApprovalMode?: PythonExecutionApprovalMode;
   navigationAdapter?: ChatNavigationAdapter;
   onCreateSessionName?: (message: string) => string;
   errorMessageOnCreate?: string;
   preSessionLeadingAction?: React.ReactNode;
   stagedAttachmentTray?: ChatInputAreaSlot;
   statusBanner?: ChatInputAreaSlot;
   composerHeaderContent?: ChatInputAreaSlot;
   composerContent?: ChatInputAreaSlot;
   onConfigureModel?: () => void;
   isBusy?: boolean;
   errorHandler?: Parameters<typeof useChat>[1] extends infer T
      ? T extends { errorHandler?: infer H }
         ? H
         : never
      : never;
}

export type ChatInputAreaChatState = Pick<
   UseChatReturn,
   | "sendMessage"
   | "createChatSession"
   | "isLoading"
   | "isMessagesLoading"
   | "isAvailable"
   | "error"
   | "navigateHistory"
   | "chatSession"
   | "setPythonExecutionApprovalMode"
   | "setModelSelectionId"
>;

export interface ChatInputAreaViewProps extends ChatInputAreaProps {
   chat: ChatInputAreaChatState;
}

export const ChatInputAreaView: React.FC<ChatInputAreaViewProps> = ({
   chat,
   project,
   foundationModels = [],
   sessionId,
   modelSelectionId,
   showWarning = false,
   onSubmitMessage,
   contextAccessory,
   sessionSettingsAccessory,
   defaultPythonExecutionApprovalMode,
   navigationAdapter,
   onCreateSessionName,
   errorMessageOnCreate,
   preSessionLeadingAction,
   stagedAttachmentTray,
   statusBanner,
   composerHeaderContent,
   composerContent,
   onConfigureModel,
   isBusy = false
}) => {
   const { token } = useToken();
   const { message } = useUiApp();
   const { t } = useTranslation("chat");
   const resolvedErrorMessageOnCreate =
      errorMessageOnCreate ?? t("errors.failedCreateSession");
   const [inputValue, setInputValue] = useState("");
   const [pendingApprovalOverride, setPendingApprovalOverride] = useState<{
      sessionId: string | null;
      mode: PythonExecutionApprovalMode;
   } | null>(null);
   const {
      sendMessage,
      createChatSession,
      isLoading: isAiResponding,
      isMessagesLoading,
      isAvailable,
      error,
      navigateHistory,
      chatSession,
      setPythonExecutionApprovalMode,
      setModelSelectionId
   } = chat;
   const storeModelSelectionId = useChatSessionStore(
      (state) => state.modelSelectionId
   );
   const currentSessionId = chatSession?.id ?? null;
   const pendingApprovalMode =
      pendingApprovalOverride?.sessionId === currentSessionId
         ? pendingApprovalOverride.mode
         : null;

   const handleApprovalModeChange = useCallback(
      async (mode: PythonExecutionApprovalMode) => {
         setPendingApprovalOverride({ sessionId: currentSessionId, mode });

         if (!currentSessionId) {
            return;
         }

         const success = await setPythonExecutionApprovalMode(mode);
         if (!success) {
            message.error(t("errors.failedUpdateApprovalMode"));
         }
         setPendingApprovalOverride((current) =>
            current?.sessionId === currentSessionId && current.mode === mode
               ? null
               : current
         );
      },
      [currentSessionId, message, setPythonExecutionApprovalMode, t]
   );

   const effectiveApprovalMode =
      pendingApprovalMode ??
      chatSession?.pythonExecutionApprovalMode ??
      defaultPythonExecutionApprovalMode ??
      "always_ask";

   const handleSendMessage = useCallback(async () => {
      if (!inputValue.trim()) {
         return;
      }

      const messageToSend = inputValue;
      setInputValue("");

      if (onSubmitMessage) {
         try {
            await onSubmitMessage(messageToSend, {
               pythonExecutionApprovalMode: effectiveApprovalMode
            });
         } catch (error) {
            setInputValue(messageToSend);
            console.error("Failed to submit message:", error);
         }
         return;
      }

      if (!chatSession?.id) {
         try {
            const defaultSessionName = onCreateSessionName
               ? onCreateSessionName(messageToSend)
               : buildSeedSessionTitle(messageToSend);
            const newSession = await createChatSession(
               defaultSessionName,
               undefined,
               {
                  pythonExecutionApprovalMode: effectiveApprovalMode
               }
            );

            if (newSession?.id) {
               if (navigationAdapter) {
                  await navigationAdapter.onSessionCreated({
                     project,
                     sessionId: newSession.id,
                     initialMessage: messageToSend
                  });
                  return;
               }

               await sendMessage(messageToSend);
               return;
            }

            setInputValue(messageToSend);
            message.error(error || resolvedErrorMessageOnCreate);
            return;
         } catch (error) {
            setInputValue(messageToSend);
            message.error(resolvedErrorMessageOnCreate);
            console.error(error);
            return;
         }
      }

      if (!isAvailable) {
         setInputValue(messageToSend);
         return;
      }

      try {
         await sendMessage(messageToSend);
      } catch (error) {
         setInputValue(messageToSend);
         console.error("Failed to send message:", error);
      }
   }, [
      chatSession?.id,
      createChatSession,
      error,
      resolvedErrorMessageOnCreate,
      inputValue,
      isAvailable,
      message,
      navigationAdapter,
      onCreateSessionName,
      onSubmitMessage,
      effectiveApprovalMode,
      project,
      sendMessage
   ]);

   const handleKeyDown = useCallback(
      (event: React.KeyboardEvent) => {
         if (event.key === "ArrowUp") {
            event.preventDefault();
            const historyMessage = navigateHistory("up");
            if (historyMessage !== null) {
               setInputValue(historyMessage);
            }
         } else if (event.key === "ArrowDown") {
            event.preventDefault();
            const historyMessage = navigateHistory("down");
            if (historyMessage !== null) {
               setInputValue(historyMessage);
            }
         }
      },
      [navigateHistory]
   );

   const modelMenuItems = foundationModels.map((foundationModel) => {
      const processingMeta = getModelProcessingMeta(
         foundationModel.connectionKind,
         foundationModel.providerConfig?.endpointBaseUrl ??
            foundationModel.endpointBaseUrl
      );

      return {
         key: foundationModel.selectionId,
         label: (
            <Flex vertical>
               <Typography.Text strong>
                  {foundationModel.displayName}
               </Typography.Text>
               <Typography.Text
                  type="secondary"
                  style={{ fontSize: 12 }}
                  title={processingMeta.description}
               >
                  {foundationModel.connectionKind} ·{" "}
                  {processingMeta.displayLabel}
               </Typography.Text>
            </Flex>
         ),
         disabled: !!chatSession
      };
   });

   const selectedModelId =
      chatSession?.modelSelectionId ||
      storeModelSelectionId ||
      modelSelectionId ||
      undefined;
   const selectedModel = foundationModels.find(
      (item) => item.selectionId === selectedModelId
   );
   const selectedModelProcessingMeta = selectedModel
      ? getModelProcessingMeta(
           selectedModel.connectionKind,
           selectedModel.providerConfig?.endpointBaseUrl ??
              selectedModel.endpointBaseUrl
        )
      : undefined;
   const hasAvailableModels = foundationModels.length > 0;
   const metadataButtonStyle = {
      color: token.colorTextSecondary,
      maxWidth: "200px",
      minWidth: 0,
      flexShrink: 1,
      display: "inline-flex",
      alignItems: "center",
      justifyContent: "flex-start",
      fontSize: token.fontSizeSM,
      height: 24,
      paddingInline: 4
   } as const;
   const metadataLabelStyle = {
      display: "block",
      minWidth: 0,
      overflow: "hidden",
      textOverflow: "ellipsis",
      whiteSpace: "nowrap"
   } as const;
   const approvalModeLabel =
      effectiveApprovalMode === "auto_approve"
         ? t("codeExecution.autoExecution")
         : t("codeExecution.askFirst");
   const senderBusy = isAiResponding || isMessagesLoading || isBusy;
   const renderContext: ChatInputAreaRenderContext = {
      inputValue,
      hasInput: inputValue.trim().length > 0,
      sessionId,
      isBusy: senderBusy,
      setInputValue
   };
   const sessionSettingsRenderContext: ChatInputAreaSessionSettingsRenderContext =
      {
         pythonExecutionApprovalMode: effectiveApprovalMode,
         onPythonExecutionApprovalModeChange: handleApprovalModeChange,
         disabled: senderBusy || !isAvailable || !hasAvailableModels
      };
   const resolveSlot = (slot?: ChatInputAreaSlot) =>
      typeof slot === "function" ? slot(renderContext) : slot;
   const resolveSessionSettingsSlot = (
      slot?: ChatInputAreaSessionSettingsSlot
   ) =>
      typeof slot === "function" ? slot(sessionSettingsRenderContext) : slot;
   const resolvedStatusBanner = resolveSlot(statusBanner);
   const resolvedAttachmentTray = resolveSlot(stagedAttachmentTray);
   const resolvedComposerHeaderContent = resolveSlot(composerHeaderContent);
   const resolvedComposerContent = resolveSlot(composerContent);
   const resolvedSessionSettingsAccessory = resolveSessionSettingsSlot(
      sessionSettingsAccessory
   );

   return (
      <div style={{ padding: "16px 0", flexShrink: 0 }}>
         {resolvedStatusBanner && (
            <div style={{ maxWidth: "800px", margin: "0 auto 12px" }}>
               {resolvedStatusBanner}
            </div>
         )}
         {resolvedAttachmentTray && (
            <div style={{ maxWidth: "800px", margin: "0 auto 12px" }}>
               {resolvedAttachmentTray}
            </div>
         )}
         {resolvedComposerContent && (
            <div style={{ maxWidth: "800px", margin: "0 auto 12px" }}>
               {resolvedComposerContent}
            </div>
         )}
         <Sender
            placeholder={
               !hasAvailableModels
                  ? t("input.placeholderNoModel")
                  : t("input.placeholder")
            }
            value={inputValue}
            onChange={setInputValue}
            onSubmit={handleSendMessage}
            onKeyDown={handleKeyDown}
            loading={senderBusy}
            disabled={senderBusy || !isAvailable || !hasAvailableModels}
            header={
               resolvedComposerHeaderContent ? (
                  <Sender.Header
                     open={true}
                     closable={false}
                     styles={{
                        content: {
                           padding: "6px 12px"
                        }
                     }}
                  >
                     {resolvedComposerHeaderContent}
                  </Sender.Header>
               ) : (
                  false
               )
            }
            suffix={false}
            style={{
               maxWidth: "800px",
               margin: "0 auto",
               boxShadow: token.boxShadowTertiary,
               borderRadius: token.borderRadiusLG
            }}
            footer={(actionNode) => (
               <Flex
                  justify="space-between"
                  align="center"
                  gap="small"
                  style={{ minWidth: 0 }}
               >
                  <Flex
                     gap="small"
                     align="center"
                     wrap="wrap"
                     style={{ minWidth: 0, flex: "1 1 auto" }}
                  >
                     {preSessionLeadingAction}
                     {contextAccessory}
                     {foundationModels.length > 1 ? (
                        <Dropdown
                           menu={{
                              items: modelMenuItems,
                              selectedKeys: [selectedModelId || ""],
                              onClick: ({ key }) => {
                                 if (!chatSession) {
                                    setModelSelectionId(key as string);
                                 }
                              }
                           }}
                        >
                           <Button
                              size="small"
                              type="text"
                              style={metadataButtonStyle}
                              title={selectedModelProcessingMeta?.description}
                              icon={
                                 <RobotOutlined style={{ flex: "0 0 auto" }} />
                              }
                           >
                              <span style={metadataLabelStyle}>
                                 {selectedModel?.displayName ||
                                    t("input.modelLabel")}
                              </span>
                           </Button>
                        </Dropdown>
                     ) : (
                        <Button
                           size="small"
                           type="text"
                           disabled
                           style={metadataButtonStyle}
                           title={selectedModelProcessingMeta?.description}
                           icon={<RobotOutlined style={{ flex: "0 0 auto" }} />}
                        >
                           <span style={metadataLabelStyle}>
                              {selectedModel?.displayName ||
                                 t("input.modelLabel")}
                           </span>
                        </Button>
                     )}
                     {sessionSettingsAccessory ? (
                        resolvedSessionSettingsAccessory
                     ) : (
                        <Dropdown
                           menu={{
                              items: [
                                 {
                                    type: "group",
                                    label: t("codeExecution.group"),
                                    children: [
                                       {
                                          key: "always_ask",
                                          label: t("codeExecution.askFirst")
                                       },
                                       {
                                          key: "auto_approve",
                                          label: t(
                                             "codeExecution.autoExecution"
                                          )
                                       }
                                    ]
                                 }
                              ],
                              selectedKeys: [effectiveApprovalMode],
                              onClick: ({ key }) =>
                                 void handleApprovalModeChange(
                                    key as PythonExecutionApprovalMode
                                 )
                           }}
                        >
                           <Button
                              size="small"
                              type="text"
                              style={metadataButtonStyle}
                              icon={
                                 <CodeOutlined style={{ flex: "0 0 auto" }} />
                              }
                           >
                              <span style={metadataLabelStyle}>
                                 {approvalModeLabel}
                              </span>
                           </Button>
                        </Dropdown>
                     )}
                  </Flex>
                  {actionNode}
               </Flex>
            )}
         />
         {!hasAvailableModels && (
            <Flex
               align="center"
               justify="center"
               gap={8}
               wrap="wrap"
               style={{ marginTop: "8px" }}
            >
               <Typography.Text type="secondary" style={{ fontSize: "12px" }}>
                  {t("input.noModelAvailable")}
               </Typography.Text>
               {onConfigureModel && (
                  <Button
                     size="small"
                     type="primary"
                     onClick={onConfigureModel}
                  >
                     {t("input.connectModel")}
                  </Button>
               )}
            </Flex>
         )}
         {showWarning && (
            <Typography.Text
               type="secondary"
               style={{
                  fontSize: "12px",
                  display: "block",
                  textAlign: "center",
                  marginTop: "8px"
               }}
            >
               {t("input.agentWarning")}
            </Typography.Text>
         )}
      </div>
   );
};

/**
 * Approval fallback for the standalone composer, which has no transcript host
 * to render the inline approval card.
 */
function useStandalonePythonApproval(): (
   request: PendingPythonExecutionRequest
) => Promise<PythonExecutionApprovalDecision> {
   const { modal } = useUiApp();
   const { t } = useTranslation("chat");
   const { token } = useToken();

   return useCallback(
      (request) =>
         new Promise<PythonExecutionApprovalDecision>((resolve) => {
            let autoApproveFutureRuns = false;
            modal.confirm({
               title: t("approval.title"),
               okText: t("approval.approve"),
               cancelText: t("approval.reject"),
               width: 720,
               content: (
                  <Flex vertical gap="middle">
                     <Typography.Text type="secondary">
                        {request.targetType === "notebook"
                           ? t("approval.notebookTargetFallback")
                           : t("approval.sessionTarget")}
                     </Typography.Text>
                     {request.targetType === "session" && (
                        <Typography.Text type="secondary">
                           {t("approval.sessionDescription")}
                        </Typography.Text>
                     )}
                     <pre
                        style={{
                           margin: 0,
                           padding: 12,
                           maxHeight: 320,
                           overflow: "auto",
                           whiteSpace: "pre-wrap",
                           background: token.colorFillAlter,
                           borderRadius: token.borderRadius
                        }}
                     >
                        {request.code}
                     </pre>
                     <Checkbox
                        onChange={(event) => {
                           autoApproveFutureRuns = event.target.checked;
                        }}
                     >
                        {t("approval.autoApprove")}
                     </Checkbox>
                  </Flex>
               ),
               onOk: () => resolve({ approved: true, autoApproveFutureRuns }),
               onCancel: () =>
                  resolve({
                     approved: false,
                     reason: t("approval.rejectedReason")
                  })
            });
         }),
      [modal, t, token.borderRadius, token.colorFillAlter]
   );
}

/**
 * Standalone composer that owns its own chat hook. Screens that already own a
 * `useChat` instance should render {@link ChatInputAreaView} with that state
 * instead so only one chat hook instance exists per page.
 */
export const ChatInputArea: React.FC<ChatInputAreaProps> = (props) => {
   const { project, sessionId, modelSelectionId, errorHandler } = props;
   const requestPythonExecutionApproval = useStandalonePythonApproval();
   const chat = useChat(project, {
      sessionId: sessionId || undefined,
      modelSelectionId,
      requestPythonExecutionApproval,
      errorHandler
   });

   return <ChatInputAreaView {...props} chat={chat} />;
};

export default ChatInputArea;
