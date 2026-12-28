import { useApiErrorHandler } from "@/hooks/useApiErrorHandler";
import { useCodeExecutionSettings } from "@/hooks/useCodeExecutionSettings";
import {
   ChatInputArea as SharedChatInputArea,
   ChatInputAreaView,
   type ChatInputAreaChatState,
   type ChatInputAreaProps as SharedChatInputAreaProps
} from "@kontext-tech/chat";
import { useSiteConfigStore } from "@kontext-tech/common";
import { useProject } from "@kontext-tech/project";
import { SiteFeature, type ModelCatalogEntry } from "@kontext-tech/schema";
import React from "react";
import { useNavigate } from "react-router-dom";
import { useRoute } from "@/hooks/useRoute";
import { RouteNames } from "@/types";

interface ChatInputAreaProps {
   foundationModels?: ModelCatalogEntry[];
   sessionId?: string | null;
   modelSelectionId?: string | undefined;
   showWarning?: boolean;
   onSubmitMessage?: SharedChatInputAreaProps["onSubmitMessage"];
   contextAccessory?: React.ReactNode;
   sessionSettingsAccessory?: SharedChatInputAreaProps["sessionSettingsAccessory"];
   preSessionLeadingAction?: SharedChatInputAreaProps["preSessionLeadingAction"];
   stagedAttachmentTray?: SharedChatInputAreaProps["stagedAttachmentTray"];
   statusBanner?: SharedChatInputAreaProps["statusBanner"];
   composerHeaderContent?: SharedChatInputAreaProps["composerHeaderContent"];
   composerContent?: SharedChatInputAreaProps["composerContent"];
   isBusy?: boolean;
   /** Screen-owned chat hook state; avoids a second useChat instance. */
   chat?: ChatInputAreaChatState;
}

const ProjectChatInputArea: React.FC<ChatInputAreaProps> = ({
   foundationModels = [],
   sessionId,
   modelSelectionId,
   showWarning = false,
   onSubmitMessage,
   contextAccessory,
   sessionSettingsAccessory,
   preSessionLeadingAction,
   stagedAttachmentTray,
   statusBanner,
   composerHeaderContent,
   composerContent,
   isBusy,
   chat
}) => {
   const { currentProject } = useProject();
   const apiErrorHandler = useApiErrorHandler();
   const navigate = useNavigate();
   const { getRoutePath, getGeneralRoutePath } = useRoute();
   const siteConfig = useSiteConfigStore((state) => state.siteConfig);
   const isLocalMode =
      siteConfig?.features?.includes(SiteFeature.LOCAL_MODE) ?? false;
   const { defaultApprovalMode } = useCodeExecutionSettings({
      enabled: isLocalMode
   });

   if (!currentProject) {
      return null;
   }

   const sharedProps: SharedChatInputAreaProps = {
      project: currentProject,
      foundationModels,
      sessionId,
      modelSelectionId,
      showWarning,
      onSubmitMessage,
      contextAccessory,
      sessionSettingsAccessory,
      preSessionLeadingAction,
      stagedAttachmentTray,
      statusBanner,
      composerHeaderContent,
      composerContent,
      defaultPythonExecutionApprovalMode: defaultApprovalMode,
      isBusy,
      onConfigureModel: () =>
         navigate(getGeneralRoutePath(RouteNames.USER_MODEL_CONNECTIONS)),
      errorHandler: apiErrorHandler,
      navigationAdapter: {
         onSessionCreated: async ({
            project,
            sessionId: createdSessionId,
            initialMessage
         }) => {
            const path = getRoutePath(
               RouteNames.PROJECT_CHAT_SESSION_DETAIL,
               project,
               { sessionId: createdSessionId }
            );
            navigate(path, { state: { initialMessage } });
         }
      }
   };

   return chat ? (
      <ChatInputAreaView {...sharedProps} chat={chat} />
   ) : (
      <SharedChatInputArea {...sharedProps} />
   );
};

export default ProjectChatInputArea;
