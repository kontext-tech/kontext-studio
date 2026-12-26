import { useApiErrorHandler } from "@/hooks/useApiErrorHandler";
import {
   ModelProviderSettingsPanel,
   type ModelProviderSettingsPanelHandle
} from "@kontext-tech/account";
import { PlusOutlined } from "@kontext-tech/icons";
import { ProjectService } from "@kontext-tech/project";
import { useService } from "@kontext-tech/app-runtime/hooks";
import { useUiFeedback } from "@kontext-tech/ui";
import { Button, Flex, Typography } from "antd";
import { useCallback, useRef } from "react";

const getFoundationModelLoadError = (error?: {
   title?: string;
   messages?: string[];
}) =>
   error?.messages?.[0] || error?.title || "Failed to load the model catalog.";

const ModelProvidersSection = () => {
   const apiErrorHandler = useApiErrorHandler();
   const ui = useUiFeedback();
   const projectService = useService(ProjectService, apiErrorHandler);
   const panelRef = useRef<ModelProviderSettingsPanelHandle>(null);
   const loadFoundationModels = useCallback(async () => {
      const response = await projectService.getFoundationModels();
      if (!response.succeed || !response.data) {
         throw new Error(getFoundationModelLoadError(response.error));
      }

      return response.data;
   }, [projectService]);

   return (
      <Flex vertical gap="middle">
         <Flex justify="space-between" align="flex-start" gap="middle" wrap>
            <Flex vertical gap={4} style={{ maxWidth: 680 }}>
               <Typography.Title level={4} style={{ margin: 0 }}>
                  AI Models
               </Typography.Title>
               <Typography.Text type="secondary">
                  Manage the model connections used for chat and other AI
                  features.
               </Typography.Text>
            </Flex>
            <Button
               type="primary"
               icon={<PlusOutlined />}
               onClick={() => panelRef.current?.openAddConnection()}
            >
               Add Provider
            </Button>
         </Flex>

         <ModelProviderSettingsPanel
            ref={panelRef}
            errorHandler={apiErrorHandler}
            loadFoundationModels={loadFoundationModels}
            ui={ui}
         />
      </Flex>
   );
};

export default ModelProvidersSection;
