import { useFileAccessSettings } from "@/hooks/useFileAccessSettings";
import { folderContainsManagedStorage } from "@/utils/fileAccess";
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
               : "Failed to update file access settings."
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
         ui.message.info("That path is already allowed.");
         return;
      }

      const grant = async () => {
         if (
            await commitAllowedPaths([...settings.allowedPaths, grantedPath])
         ) {
            setPathInput("");
            ui.message.success("Access granted.");
         }
      };

      if (containsKontextData(grantedPath)) {
         ui.modal.confirm({
            title: "Allow access to Kontext's own data folder?",
            icon: <WarningOutlined />,
            content: (
               <Typography.Paragraph style={{ marginBottom: 0 }}>
                  <Typography.Text code>{grantedPath}</Typography.Text> contains
                  Kontext&apos;s managed storage (
                  <Typography.Text code>{storageRoot}</Typography.Text>) and its
                  configuration, database, and credentials. Kontext will be able
                  to read and write everything in this folder. Grant a more
                  specific subfolder when possible.
               </Typography.Paragraph>
            ),
            okText: "Allow Anyway",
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
         ui.message.success("Access removed.");
      }
   };

   return (
      <Flex vertical gap="middle" style={{ maxWidth: 820 }}>
         <Flex justify="space-between" align="flex-start" gap="middle" wrap>
            <Flex vertical gap={4}>
               <Typography.Title level={4} style={{ margin: 0 }}>
                  File Access
               </Typography.Title>
               <Typography.Text type="secondary">
                  Kontext can read and write files only inside its managed
                  storage and the files and folders you allow here. Grants apply
                  immediately and are saved for future launches.
               </Typography.Text>
            </Flex>
            <Button
               onClick={() => void refresh()}
               loading={isLoading}
               disabled={isSaving}
            >
               Refresh
            </Button>
         </Flex>

         {errorMessage && (
            <Alert
               type="error"
               showIcon
               message="Could not load file access settings"
               description={errorMessage}
            />
         )}

         {isLoading && !settings ? (
            <Flex justify="center" style={{ padding: "60px 0" }}>
               <Spin size="large" />
            </Flex>
         ) : !settings ? (
            <Empty description="File access settings are unavailable." />
         ) : (
            <Space orientation="vertical" size={16} style={{ width: "100%" }}>
               <Card size="small" title="Managed storage">
                  <Flex vertical gap={4}>
                     <Typography.Text code>
                        {settings.storageRoot}
                     </Typography.Text>
                     <Typography.Text type="secondary">
                        Always accessible. Use this folder for data Kontext
                        should manage directly.
                     </Typography.Text>
                  </Flex>
               </Card>

               <Card size="small" title="Allowed files and folders">
                  {settings.allowedPaths.length === 0 ? (
                     <Typography.Text type="secondary">
                        No extra files or folders are allowed yet.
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
                                       Contains Kontext data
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
                                 Remove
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
                        Add Path
                     </Button>
                  </Flex>
                  <Typography.Text
                     type="secondary"
                     style={{ display: "block", marginTop: 8 }}
                  >
                     Enter a file path to allow only that file, or a folder path
                     to allow everything inside it. Some databases create
                     sibling files (for example SQLite WAL files), so a folder
                     grant may be needed. Paths removed here stop being
                     reachable.
                  </Typography.Text>
               </Card>

               {settings.environmentPaths.length > 0 && (
                  <Card size="small" title="From KONTEXT_ALLOWED_PATHS">
                     <Flex vertical gap="small">
                        {settings.environmentPaths.map((path) => (
                           <Flex key={path} align="center" gap="small" wrap>
                              <Typography.Text code>{path}</Typography.Text>
                              <Tag>Environment</Tag>
                           </Flex>
                        ))}
                     </Flex>
                     <Typography.Text
                        type="secondary"
                        style={{ display: "block", marginTop: 8 }}
                     >
                        Read-only here. Change the environment variable to
                        update these entries.
                     </Typography.Text>
                  </Card>
               )}
            </Space>
         )}
      </Flex>
   );
};

export default FileAccessSection;
