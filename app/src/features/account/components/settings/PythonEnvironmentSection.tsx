import { usePythonEnvironment } from "@/hooks/usePythonEnvironment";
import CodeExecutionSettingsCard from "@/features/account/components/settings/CodeExecutionSettingsCard";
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
         ui.success("Python environment prepared successfully.");
      } catch (error) {
         ui.error(
            error instanceof Error
               ? error.message
               : "Failed to prepare Python environment."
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
         ui.success(
            `Packages installed successfully. The runtime now lists ${extraCount} extra ${extraCount === 1 ? "package" : "packages"}.`
         );
         setInstallSpecs([]);
      } catch (error) {
         ui.error(
            error instanceof Error
               ? error.message
               : "Failed to install Python packages."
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
            Refresh
         </Button>
         {environment && !environment.initialized && (
            <Button
               type="primary"
               icon={<CodeOutlined />}
               loading={isPreparing}
               disabled={isInstalling}
               onClick={() => void handlePrepare()}
            >
               Prepare Environment
            </Button>
         )}
      </Space>
   );

   return (
      <Flex vertical gap="middle">
         <Flex justify="space-between" align="flex-start" gap="middle" wrap>
            <Flex vertical gap={4} style={{ maxWidth: 720 }}>
               <Typography.Title level={4} style={{ margin: 0 }}>
                  Python Environment
               </Typography.Title>
               <Typography.Text type="secondary">
                  Inspect and prepare the Python runtime for notebooks and chat,
                  and set the default code execution mode for new chats.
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
            <CodeExecutionSettingsCard />
            {isLoading ? (
               <Flex justify="center" style={{ padding: "80px 0" }}>
                  <Spin size="large" />
               </Flex>
            ) : !environment ? (
               <Empty
                  description={
                     errorMessage ??
                     "Python environment details are unavailable."
                  }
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
                        message="Preparing the Python environment failed"
                        description={prepareErrorMessage}
                     />
                  )}

                  {installErrorMessage && (
                     <Alert
                        type="error"
                        showIcon
                        message="Installing Python packages failed"
                        description={installErrorMessage}
                     />
                  )}

                  {!environment.available && (
                     <Alert
                        type="warning"
                        showIcon
                        message="Python environment is not available in this deployment."
                     />
                  )}

                  {!environment.initialized && environment.available && (
                     <Alert
                        type="info"
                        showIcon
                        message="Environment not prepared yet"
                        description="Use Prepare Environment to bootstrap the managed runtime and install its base packages."
                     />
                  )}

                  <Card>
                     <Descriptions
                        title="Runtime Details"
                        column={2}
                        size="small"
                        items={[
                           {
                              key: "displayLabel",
                              label: "Runtime Identity",
                              children: environment.displayLabel
                           },
                           {
                              key: "status",
                              label: "Status",
                              children: environment.initialized ? (
                                 <Tag color="green">Ready</Tag>
                              ) : (
                                 <Tag color="gold">Needs preparation</Tag>
                              )
                           },
                           {
                              key: "backend",
                              label: "Backend",
                              children: environment.backend
                           },
                           {
                              key: "runtimeProfile",
                              label: "Runtime Profile",
                              children: environment.runtimeProfile
                           },
                           {
                              key: "pythonVersion",
                              label: "Python Version",
                              children: environment.pythonVersion
                           },
                           {
                              key: "packageSource",
                              label: "Package Source",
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
                              label: "Packages",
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
                              Install Extra Packages
                           </Typography.Title>
                           <Typography.Paragraph
                              type="secondary"
                              style={{ marginBottom: 12 }}
                           >
                              Installed packages join the notebook import
                              whitelist. Re-preparing the environment removes
                              them.
                           </Typography.Paragraph>
                           <Space.Compact style={{ width: "100%" }}>
                              <Select
                                 mode="tags"
                                 style={{ width: "100%" }}
                                 placeholder="e.g. sympy==1.13.1 or beautifulsoup4"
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
                                 Install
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
