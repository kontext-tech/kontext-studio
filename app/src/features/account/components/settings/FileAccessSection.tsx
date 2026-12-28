import { useFileAccessSettings } from "@/hooks/useFileAccessSettings";
import { folderContainsManagedStorage } from "@/utils/fileAccess";
import { Trans, useTranslation } from "@kontext-tech/i18n";
import {
   DeleteOutlined,
   PlusOutlined,
   WarningOutlined
} from "@kontext-tech/icons";
import { useUiApp } from "@kontext-tech/ui";
import {
   Alert,
   Button,
   Card,
   Empty,
   Flex,
   Input,
   Space,
   Spin,
   Tag,
   Typography
} from "antd";
import { useState } from "react";

const FileAccessSection = () => {
   const { t } = useTranslation("settings");
   const ui = useUiApp();
   const {
      settings,
      isLoading,
      errorMessage,
      refresh,
      saveAllowedPaths,
      isSaving
   } = useFileAccessSettings();
   const [pathInput, setPathInput] = useState("");

   const storageRoot = settings?.storageRoot ?? "";
   const containsKontextData = (folder: string) =>
      folderContainsManagedStorage(folder, storageRoot);

   const commitAllowedPaths = async (paths: string[]) => {
      try {
         await saveAllowedPaths(paths);
         return true;
      } catch (error) {
         ui.message.error(
            error instanceof Error
               ? error.message
               : t("fileAccess.updateFailed")
         );
         return false;
      }
   };

   const handleAdd = async () => {
      const grantedPath = pathInput.trim();
      if (!grantedPath || !settings) {
         return;
      }
      if (settings.allowedPaths.includes(grantedPath)) {
         ui.message.info(t("fileAccess.alreadyAllowed"));
         return;
      }

      const grant = async () => {
         if (
            await commitAllowedPaths([...settings.allowedPaths, grantedPath])
         ) {
            setPathInput("");
            ui.message.success(t("fileAccess.granted"));
         }
      };

      if (containsKontextData(grantedPath)) {
         ui.modal.confirm({
            title: t("fileAccess.ownDataWarningTitle"),
            icon: <WarningOutlined />,
            content: (
               <Typography.Paragraph style={{ marginBottom: 0 }}>
                  <Trans
                     ns="settings"
                     i18nKey="fileAccess.ownDataWarning"
                     values={{ path: grantedPath, storage: storageRoot }}
                     components={{ code: <Typography.Text code /> }}
                  />
               </Typography.Paragraph>
            ),
            okText: t("fileAccess.allowAnyway"),
            okButtonProps: { danger: true },
            onOk: grant
         });
         return;
      }

      await grant();
   };

   const handleRemove = async (path: string) => {
      if (!settings) {
         return;
      }
      if (
         await commitAllowedPaths(
            settings.allowedPaths.filter((entry) => entry !== path)
         )
      ) {
         ui.message.success(t("fileAccess.removed"));
      }
   };

   return (
      <Flex vertical gap="middle" style={{ maxWidth: 820 }}>
         <Flex justify="space-between" align="flex-start" gap="middle" wrap>
            <Flex vertical gap={4}>
               <Typography.Title level={4} style={{ margin: 0 }}>
                  {t("fileAccess.title")}
               </Typography.Title>
               <Typography.Text type="secondary">
                  {t("fileAccess.description")}
               </Typography.Text>
            </Flex>
            <Button
               onClick={() => void refresh()}
               loading={isLoading}
               disabled={isSaving}
            >
               {t("fileAccess.refresh")}
            </Button>
         </Flex>

         {errorMessage && (
            <Alert
               type="error"
               showIcon
               message={t("fileAccess.loadFailedTitle")}
               description={errorMessage}
            />
         )}

         {isLoading && !settings ? (
            <Flex justify="center" style={{ padding: "60px 0" }}>
               <Spin size="large" />
            </Flex>
         ) : !settings ? (
            <Empty description={t("fileAccess.unavailable")} />
         ) : (
            <Space orientation="vertical" size={16} style={{ width: "100%" }}>
               <Card size="small" title={t("fileAccess.managedStorage")}>
                  <Flex vertical gap={4}>
                     <Typography.Text code>
                        {settings.storageRoot}
                     </Typography.Text>
                     <Typography.Text type="secondary">
                        {t("fileAccess.managedStorageDescription")}
                     </Typography.Text>
                  </Flex>
               </Card>

               <Card size="small" title={t("fileAccess.allowedPaths")}>
                  {settings.allowedPaths.length === 0 ? (
                     <Typography.Text type="secondary">
                        {t("fileAccess.noAllowedPaths")}
                     </Typography.Text>
                  ) : (
                     <Flex vertical gap="small">
                        {settings.allowedPaths.map((path) => (
                           <Flex
                              key={path}
                              align="center"
                              justify="space-between"
                              gap="small"
                              wrap
                           >
                              <Flex align="center" gap="small" wrap>
                                 <Typography.Text code>{path}</Typography.Text>
                                 {containsKontextData(path) && (
                                    <Tag
                                       icon={<WarningOutlined />}
                                       color="warning"
                                    >
                                       {t("fileAccess.containsKontextData")}
                                    </Tag>
                                 )}
                              </Flex>
                              <Button
                                 size="small"
                                 danger
                                 icon={<DeleteOutlined />}
                                 disabled={isSaving}
                                 onClick={() => void handleRemove(path)}
                              >
                                 {t("fileAccess.remove")}
                              </Button>
                           </Flex>
                        ))}
                     </Flex>
                  )}

                  <Flex gap="small" style={{ marginTop: 16 }} wrap>
                     <Input
                        value={pathInput}
                        onChange={(event) => setPathInput(event.target.value)}
                        onPressEnter={() => void handleAdd()}
                        placeholder="/Users/you/data or /Users/you/data/sales.sqlite"
                        disabled={isSaving}
                        style={{ flex: 1, minWidth: 260 }}
                     />
                     <Button
                        type="primary"
                        icon={<PlusOutlined />}
                        loading={isSaving}
                        disabled={!pathInput.trim()}
                        onClick={() => void handleAdd()}
                     >
                        {t("fileAccess.addPath")}
                     </Button>
                  </Flex>
                  <Typography.Text
                     type="secondary"
                     style={{ display: "block", marginTop: 8 }}
                  >
                     {t("fileAccess.inputHelp")}
                  </Typography.Text>
               </Card>

               {settings.environmentPaths.length > 0 && (
                  <Card size="small" title={t("fileAccess.envPathsTitle")}>
                     <Flex vertical gap="small">
                        {settings.environmentPaths.map((path) => (
                           <Flex key={path} align="center" gap="small" wrap>
                              <Typography.Text code>{path}</Typography.Text>
                              <Tag>{t("fileAccess.environmentTag")}</Tag>
                           </Flex>
                        ))}
                     </Flex>
                     <Typography.Text
                        type="secondary"
                        style={{ display: "block", marginTop: 8 }}
                     >
                        {t("fileAccess.envPathsHelp")}
                     </Typography.Text>
                  </Card>
               )}
            </Space>
         )}
      </Flex>
   );
};

export default FileAccessSection;
