import PageContainer from "@/components/layout/SeoPageContainer";
import { useOnboardingMode } from "@/features/account/hooks/useOnboardingMode";
import { useApiErrorHandler } from "@/hooks/useApiErrorHandler";
import { RouteNames } from "@/types";
import {
   ModelProviderSettingsPanel,
   type ModelProviderSettingsPanelHandle
} from "@kontext-tech/chat";
import { PlusOutlined } from "@kontext-tech/icons";
import { ProjectService } from "@kontext-tech/project";
import { useService } from "@kontext-tech/app-runtime/hooks";
import { useUiFeedback } from "@kontext-tech/ui";
import { Button, Typography } from "antd";
import { useCallback, useRef } from "react";

const getFoundationModelLoadError = (error?: {
   title?: string;
   messages?: string[];
}) =>
   error?.messages?.[0] || error?.title || "Failed to load the model catalog.";

const ModelProvidersPage = () => {
   const apiErrorHandler = useApiErrorHandler();
   const ui = useUiFeedback();
   const projectService = useService(ProjectService, apiErrorHandler);
   const panelRef = useRef<ModelProviderSettingsPanelHandle>(null);
   const { isGuided } = useOnboardingMode();
   const loadFoundationModels = useCallback(async () => {
      const response = await projectService.getFoundationModels();
      if (!response.succeed || !response.data) {
         throw new Error(getFoundationModelLoadError(response.error));
      }

      return response.data;
   }, [projectService]);

   return (
      <PageContainer
         title="AI Models"
         description="Configure the AI models available to Kontext Studio"
         routeName={RouteNames.USER_MODEL_CONNECTIONS}
         type="website"
         showBreadcrumb={false}
         actions={
            <Button
               type="primary"
               icon={<PlusOutlined />}
               onClick={() => panelRef.current?.openAddConnection()}
            >
               Add Provider
            </Button>
         }
         subContent={
            <Typography.Paragraph
               type="secondary"
               style={{ marginBottom: 0, maxWidth: 680 }}
            >
               Manage the model connections used for chat and other AI features.
            </Typography.Paragraph>
         }
      >
         <ModelProviderSettingsPanel
            ref={panelRef}
            errorHandler={apiErrorHandler}
            loadFoundationModels={loadFoundationModels}
            ui={ui}
            showDescription={false}
            displayMode="plain"
            advancedCollapsed={isGuided}
         />
      </PageContainer>
   );
};

export default ModelProvidersPage;
