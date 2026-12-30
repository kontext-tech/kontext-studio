import { useRoute } from "@/hooks/useRoute";
import { useSampleData } from "@/hooks/useSampleData";
import { formatFileSize } from "@kontext-tech/common";
import {
   DownloadOutlined,
   EyeOutlined,
   ReloadOutlined
} from "@kontext-tech/icons";
import { useTranslation } from "@kontext-tech/i18n";
import type { DatasetProfile, SampleDatasetStatus } from "@kontext-tech/schema";
import { useUiApp } from "@kontext-tech/ui";
import {
   Alert,
   Button,
   Card,
   Empty,
   Flex,
   Progress,
   Segmented,
   Space,
   Spin,
   Tag,
   Typography
} from "antd";
import { useState } from "react";
import { useNavigate } from "react-router-dom";

const isActiveDownload = (status: SampleDatasetStatus) =>
   status.state === "manifest" ||
   status.state === "downloading" ||
   status.state === "verifying";

const stateColor = (state: SampleDatasetStatus["state"]) => {
   switch (state) {
      case "ready":
         return "green";
      case "error":
         return "red";
      case "manifest":
      case "downloading":
      case "verifying":
         return "blue";
      default:
         return "default";
   }
};

const SampleDataSection = () => {
   const { t } = useTranslation("settings");
   const navigate = useNavigate();
   const { getProjectChatPath } = useRoute();
   const ui = useUiApp();
   const {
      settings,
      isLoading,
      errorMessage,
      refresh,
      restoreSampleProject,
      isRestoring,
      restoreErrorMessage,
      downloadDataset,
      isStartingDownload,
      downloadErrorMessage
   } = useSampleData({ enabled: true });
   const [selectedProfileChoice, setSelectedProfileChoice] =
      useState<DatasetProfile | null>(null);
   const isProfileAvailable = (profile: DatasetProfile) => {
      const status = settings?.profiles.find(
         (item) => item.profile === profile
      );
      return Boolean(
         status && (status.installed || (profile === "smoke" && status.bundled))
      );
   };
   const getDefaultProfile = (): DatasetProfile | null => {
      if (
         settings?.sampleProjectProfile &&
         isProfileAvailable(settings.sampleProjectProfile)
      ) {
         return settings.sampleProjectProfile;
      }
      if (isProfileAvailable("smoke")) {
         return "smoke";
      }
      if (isProfileAvailable("standard")) {
         return "standard";
      }
      return null;
   };
   const preferredProfile = getDefaultProfile();
   const selectedProfile =
      selectedProfileChoice && isProfileAvailable(selectedProfileChoice)
         ? selectedProfileChoice
         : preferredProfile;
   const profileOptions = (["smoke", "standard"] as const).map((profile) => ({
      label: t(`sampleData.profiles.${profile}.title`),
      value: profile,
      disabled: !isProfileAvailable(profile)
   }));

   const handleRestore = async () => {
      if (!selectedProfile) {
         return;
      }
      try {
         await restoreSampleProject(selectedProfile);
         ui.message.success(t("sampleData.restoreSuccess"));
      } catch (error) {
         ui.message.error(
            error instanceof Error
               ? error.message
               : t("sampleData.restoreFailed")
         );
      }
   };

   const startDownload = async (profile: DatasetProfile) => {
      try {
         await downloadDataset(profile);
         ui.message.success(t("sampleData.downloadStarted"));
      } catch (error) {
         ui.message.error(
            error instanceof Error
               ? error.message
               : t("sampleData.downloadFailed")
         );
      }
   };

   const confirmDownload = (profile: DatasetProfile) => {
      ui.modal.confirm({
         title: t("sampleData.downloadConfirmTitle"),
         content: t("sampleData.downloadConfirmDescription", {
            version: settings?.datasetVersion ?? ""
         }),
         okText: t("sampleData.download"),
         onOk: () => startDownload(profile)
      });
   };

   const openSampleProject = () => {
      if (!settings) {
         return;
      }
      navigate(
         getProjectChatPath({
            id: settings.sampleProjectId ?? settings.sampleProjectCode,
            projectName: settings.sampleProjectName,
            projectCode: settings.sampleProjectCode,
            accessLevel: "Private"
         })
      );
   };

   const renderProfile = (status: SampleDatasetStatus) => {
      const isActive = isActiveDownload(status);
      const percent =
         status.totalBytes && status.totalBytes > 0
            ? Math.min(
                 100,
                 Math.round((status.downloadedBytes / status.totalBytes) * 100)
              )
            : 0;
      const progressLabel = status.totalBytes
         ? t("sampleData.progress", {
              downloaded: formatFileSize(status.downloadedBytes),
              total: formatFileSize(status.totalBytes)
           })
         : t("sampleData.preparing");
      const canDownload = status.profile === "standard";

      return (
         <Card
            key={status.profile}
            size="small"
            title={
               <Flex align="center" gap="small" wrap>
                  <span>
                     {t(`sampleData.profiles.${status.profile}.title`)}
                  </span>
                  <Tag color={stateColor(status.state)}>
                     {t(`sampleData.state.${status.state}`)}
                  </Tag>
               </Flex>
            }
         >
            <Space orientation="vertical" size={10} style={{ width: "100%" }}>
               <Typography.Text type="secondary">
                  {t(`sampleData.profiles.${status.profile}.description`)}
               </Typography.Text>
               {status.error && (
                  <Alert type="error" showIcon message={status.error} />
               )}
               {isActive && (
                  <Flex vertical gap={4}>
                     <Progress
                        percent={percent}
                        status="active"
                        showInfo={false}
                     />
                     <Typography.Text type="secondary">
                        {progressLabel}
                     </Typography.Text>
                  </Flex>
               )}
               <Flex align="center" justify="space-between" gap="small" wrap>
                  <Flex vertical gap={2}>
                     <Typography.Text code>{status.path}</Typography.Text>
                     <Typography.Text type="secondary">
                        {status.installed && status.sizeBytes != null
                           ? t("sampleData.size", {
                                size: formatFileSize(status.sizeBytes)
                             })
                           : t("sampleData.notDownloaded")}
                        {status.installedVersion
                           ? ` · ${t("sampleData.installedVersion", {
                                version: status.installedVersion
                             })}`
                           : ""}
                     </Typography.Text>
                  </Flex>
                  {canDownload && !isActive && (
                     <Button
                        type={status.installed ? "default" : "primary"}
                        icon={<DownloadOutlined />}
                        loading={isStartingDownload}
                        onClick={() => confirmDownload(status.profile)}
                     >
                        {status.installed
                           ? t("sampleData.downloadAgain")
                           : t("sampleData.download")}
                     </Button>
                  )}
               </Flex>
            </Space>
         </Card>
      );
   };

   return (
      <Flex vertical gap="middle" style={{ maxWidth: 820 }}>
         <Flex justify="space-between" align="flex-start" gap="middle" wrap>
            <Flex vertical gap={4}>
               <Typography.Title level={4} style={{ margin: 0 }}>
                  {t("sampleData.title")}
               </Typography.Title>
               <Typography.Text type="secondary">
                  {t("sampleData.description")}
               </Typography.Text>
            </Flex>
            <Button
               icon={<ReloadOutlined />}
               onClick={() => void refresh()}
               loading={isLoading}
               disabled={isRestoring || isStartingDownload}
            >
               {t("sampleData.refresh")}
            </Button>
         </Flex>

         {errorMessage && (
            <Alert
               type="error"
               showIcon
               message={t("sampleData.loadFailed")}
               description={errorMessage}
            />
         )}
         {(restoreErrorMessage || downloadErrorMessage) && (
            <Alert
               type="error"
               showIcon
               message={restoreErrorMessage ?? downloadErrorMessage}
            />
         )}

         {isLoading && !settings ? (
            <Flex justify="center" style={{ padding: "60px 0" }}>
               <Spin size="large" />
            </Flex>
         ) : !settings ? (
            <Empty description={t("sampleData.unavailable")} />
         ) : (
            <Space orientation="vertical" size={16} style={{ width: "100%" }}>
               <Card size="small" title={t("sampleData.sampleProject.title")}>
                  <Space
                     orientation="vertical"
                     size={10}
                     style={{ width: "100%" }}
                  >
                     <Flex align="center" gap="small" wrap>
                        <Typography.Text strong>
                           {settings.sampleProjectName}
                        </Typography.Text>
                        <Tag
                           color={
                              settings.sampleProjectExists ? "green" : "default"
                           }
                        >
                           {settings.sampleProjectExists
                              ? t("sampleData.sampleProject.ready")
                              : t("sampleData.sampleProject.missing")}
                        </Tag>
                        <Tag>
                           {t("sampleData.version", {
                              version: settings.datasetVersion
                           })}
                        </Tag>
                        {settings.sampleProjectExists &&
                           settings.sampleProjectProfile && (
                              <Tag color="blue">
                                 {t(
                                    `sampleData.profiles.${settings.sampleProjectProfile}.title`
                                 )}
                              </Tag>
                           )}
                     </Flex>
                     <Typography.Text type="secondary">
                        {t("sampleData.sampleProject.description")}
                     </Typography.Text>
                     <Typography.Text type="secondary">
                        {t("sampleData.sampleProject.profileHint")}
                     </Typography.Text>
                     <Flex vertical gap={4}>
                        <Typography.Text strong>
                           {t("sampleData.sampleProject.profileLabel")}
                        </Typography.Text>
                        <Segmented
                           value={selectedProfile ?? undefined}
                           options={profileOptions}
                           disabled={isRestoring}
                           onChange={(value) =>
                              setSelectedProfileChoice(value as DatasetProfile)
                           }
                        />
                        {!selectedProfile && (
                           <Typography.Text type="secondary">
                              {t("sampleData.sampleProject.profileRequired")}
                           </Typography.Text>
                        )}
                     </Flex>
                     <Flex gap="small" wrap>
                        {settings.sampleProjectExists && (
                           <Button
                              type="primary"
                              icon={<EyeOutlined />}
                              onClick={openSampleProject}
                           >
                              {t("sampleData.sampleProject.open")}
                           </Button>
                        )}
                        <Button
                           icon={<ReloadOutlined />}
                           loading={isRestoring}
                           disabled={!selectedProfile}
                           onClick={() => void handleRestore()}
                        >
                           {settings.sampleProjectExists
                              ? t("sampleData.sampleProject.restore")
                              : t("sampleData.sampleProject.create")}
                        </Button>
                     </Flex>
                  </Space>
               </Card>
               {settings.profiles.map(renderProfile)}
            </Space>
         )}
      </Flex>
   );
};

export default SampleDataSection;
