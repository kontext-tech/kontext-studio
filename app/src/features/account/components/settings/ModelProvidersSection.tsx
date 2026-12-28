import { useApiErrorHandler } from "@/hooks/useApiErrorHandler";
import {
   ModelProviderSettingsPanel,
   type ModelProviderSettingsPanelHandle
} from "@kontext-tech/account";
import { PlusOutlined } from "@kontext-tech/icons";
import { useTranslation } from "@kontext-tech/i18n";
import { ProjectService } from "@kontext-tech/project";
import { useService } from "@kontext-tech/app-runtime/hooks";
import { useUiFeedback } from "@kontext-tech/ui";
import { Button, Flex, Typography } from "antd";
import { useCallback, useRef } from "react";

const ModelProvidersSection = () => {
   const { t } = useTranslation("settings");
   const apiErrorHandler = useApiErrorHandler();
   const ui = useUiFeedback();
   const projectService = useService(ProjectService, apiErrorHandler);
   const panelRef = useRef<ModelProviderSettingsPanelHandle>(null);
   const loadFoundationModels = useCallback(async () => {
      const response = await projectService.getFoundationModels();
      if (!response.succeed || !response.data) {
         const error = response.error;
         const message =
            error?.messages?.[0] ||
            error?.title ||
            t("models.catalogLoadFailed");
         throw new Error(message);
      }

      return response.data;
   }, [projectService, t]);

   return (
      <Flex vertical gap="middle">
         <Flex justify="space-between" align="flex-start" gap="middle" wrap>
            <Flex vertical gap={4} style={{ maxWidth: 680 }}>
               <Typography.Title level={4} style={{ margin: 0 }}>
                  {t("models.title")}
               </Typography.Title>
               <Typography.Text type="secondary">
                  {t("models.description")}
               </Typography.Text>
            </Flex>
            <Button
               type="primary"
               icon={<PlusOutlined />}
               onClick={() => panelRef.current?.openAddConnection()}
            >
               {t("models.addProvider")}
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
