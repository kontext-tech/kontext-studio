import { usePythonEnvironment } from "@/hooks/usePythonEnvironment";
import CodeExecutionSettingsSection from "@/features/account/components/settings/CodeExecutionSettingsSection";
import { useTranslation } from "@kontext-tech/i18n";
import {
   CodeOutlined,
   ImportOutlined,
   ReloadOutlined
} from "@kontext-tech/icons";
import { useUiFeedback } from "@kontext-tech/ui";
import {
   Alert,
   Button,
   Card,
   Descriptions,
   Empty,
   Flex,
   Select,
   Space,
   Spin,
   Tag,
   Typography
} from "antd";
import { useState } from "react";

const PythonEnvironmentSection = () => {
   const { t } = useTranslation("settings");
   const ui = useUiFeedback();
   const {
      environment,
      isLoading,
      errorMessage,
      prepareErrorMessage,
      isPreparing,
      isInstalling,
      installErrorMessage,
      refresh,
      prepare,
      installPackages
   } = usePythonEnvironment();
   const [installSpecs, setInstallSpecs] = useState<string[]>([]);

   const handlePrepare = async () => {
      try {
         await prepare();
         ui.success(t("python.prepareSuccess"));
      } catch (error) {
         ui.error(
            error instanceof Error ? error.message : t("python.prepareError")
         );
      }
   };

   const handleInstall = async () => {
      if (installSpecs.length === 0) {
         return;
      }
      try {
         const updatedEnvironment = await installPackages(installSpecs);
         const extraCount = updatedEnvironment.packages.filter(
            (pkg) => pkg.userInstalled
         ).length;
         ui.success(t("python.installSuccess", { count: extraCount }));
         setInstallSpecs([]);
      } catch (error) {
         ui.error(
            error instanceof Error ? error.message : t("python.installError")
         );
      }
   };

   const actions = (
      <Space>
         <Button
            icon={<ReloadOutlined />}
            onClick={() => void refresh()}
            disabled={isLoading || isPreparing || isInstalling}
         >
            {t("python.refresh")}
         </Button>
         {environment && !environment.initialized && (
            <Button
               type="primary"
               icon={<CodeOutlined />}
               loading={isPreparing}
               disabled={isInstalling}
               onClick={() => void handlePrepare()}
            >
               {t("python.prepare")}
            </Button>
         )}
      </Space>
   );

   return (
      <Flex vertical gap="middle">
         <Flex justify="space-between" align="flex-start" gap="middle" wrap>
            <Flex vertical gap={4} style={{ maxWidth: 720 }}>
               <Typography.Title level={4} style={{ margin: 0 }}>
                  {t("python.title")}
               </Typography.Title>
               <Typography.Text type="secondary">
                  {t("python.description")}
               </Typography.Text>
            </Flex>
            {actions}
         </Flex>

         <div
            style={{
               maxWidth: 760,
               display: "flex",
               flexDirection: "column",
               gap: 16
            }}
         >
            <CodeExecutionSettingsSection />
            {isLoading ? (
               <Flex justify="center" style={{ padding: "80px 0" }}>
                  <Spin size="large" />
               </Flex>
            ) : !environment ? (
               <Empty
                  description={errorMessage ?? t("python.detailsUnavailable")}
               />
            ) : (
               <Space
                  orientation="vertical"
                  size={16}
                  style={{ width: "100%" }}
               >
                  {errorMessage && (
                     <Alert type="error" showIcon message={errorMessage} />
                  )}

                  {prepareErrorMessage && (
                     <Alert
                        type="error"
                        showIcon
                        message={t("python.prepareFailedTitle")}
                        description={prepareErrorMessage}
                     />
                  )}

                  {installErrorMessage && (
                     <Alert
                        type="error"
                        showIcon
                        message={t("python.installFailedTitle")}
                        description={installErrorMessage}
                     />
                  )}

                  {!environment.available && (
                     <Alert
                        type="warning"
                        showIcon
                        message={t("python.unavailable")}
                     />
                  )}

                  {!environment.initialized && environment.available && (
                     <Alert
                        type="info"
                        showIcon
                        message={t("python.notPrepared")}
                        description={t("python.notPreparedDescription")}
                     />
                  )}

                  <Card>
                     <Descriptions
                        title={t("python.runtimeDetails")}
                        column={2}
                        size="small"
                        items={[
                           {
                              key: "displayLabel",
                              label: t("python.runtimeIdentity"),
                              children: environment.displayLabel
                           },
                           {
                              key: "status",
                              label: t("python.status"),
                              children: environment.initialized ? (
                                 <Tag color="green">{t("python.ready")}</Tag>
                              ) : (
                                 <Tag color="gold">
                                    {t("python.needsPreparation")}
                                 </Tag>
                              )
                           },
                           {
                              key: "backend",
                              label: t("python.backend"),
                              children: environment.backend
                           },
                           {
                              key: "runtimeProfile",
                              label: t("python.runtimeProfile"),
                              children: environment.runtimeProfile
                           },
                           {
                              key: "pythonVersion",
                              label: t("python.pythonVersion"),
                              children: environment.pythonVersion
                           },
                           {
                              key: "packageSource",
                              label: t("python.packageSource"),
                              children: (
                                 <Tag
                                    color={
                                       environment.packageSource === "installed"
                                          ? "blue"
                                          : "default"
                                    }
                                 >
                                    {environment.packageSource}
                                 </Tag>
                              )
                           },
                           {
                              key: "packageCount",
                              label: t("python.packages"),
                              children: environment.packages.length
                           }
                        ]}
                     />

                     {environment.available && (
                        <>
                           <Typography.Title
                              level={5}
                              style={{ marginTop: 20, marginBottom: 4 }}
                           >
                              {t("python.installExtra")}
                           </Typography.Title>
                           <Typography.Paragraph
                              type="secondary"
                              style={{ marginBottom: 12 }}
                           >
                              {t("python.installExtraDescription")}
                           </Typography.Paragraph>
                           <Space.Compact style={{ width: "100%" }}>
                              <Select
                                 mode="tags"
                                 style={{ width: "100%" }}
                                 placeholder={t("python.installPlaceholder")}
                                 value={installSpecs}
                                 onChange={setInstallSpecs}
                                 disabled={isInstalling}
                                 tokenSeparators={[","]}
                              />
                              <Button
                                 type="primary"
                                 icon={<ImportOutlined />}
                                 loading={isInstalling}
                                 disabled={
                                    installSpecs.length === 0 || isInstalling
                                 }
                                 onClick={() => void handleInstall()}
                              >
                                 {t("python.install")}
                              </Button>
                           </Space.Compact>
                        </>
                     )}
                  </Card>
               </Space>
            )}
         </div>
      </Flex>
   );
};

export default PythonEnvironmentSection;
