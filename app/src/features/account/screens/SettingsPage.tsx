import PageContainer from "@/components/layout/PageContainer";
import AppearanceSettingsSection from "@/features/account/components/settings/AppearanceSettingsSection";
import FileAccessSection from "@/features/account/components/settings/FileAccessSection";
import ModelProvidersSection from "@/features/account/components/settings/ModelProvidersSection";
import PythonEnvironmentSection from "@/features/account/components/settings/PythonEnvironmentSection";
import SampleDataSection from "@/features/account/components/settings/SampleDataSection";
import { useRoute } from "@/hooks/useRoute";
import { RouteNames } from "@/types";
import { useSiteConfigStore } from "@kontext-tech/common";
import { useTranslation } from "@kontext-tech/i18n";
import { SiteFeature } from "@kontext-tech/schema";
import { Tabs } from "antd";
import { useMemo, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";

type SettingsSectionKey =
   | "appearance"
   | "ai-models"
   | "python-environment"
   | "file-access"
   | "sample-data";

interface SettingsSectionDefinition {
   key: SettingsSectionKey;
   route: RouteNames;
   label: string;
   content: () => ReactNode;
}

const ROUTE_TO_SECTION: Partial<Record<RouteNames, SettingsSectionKey>> = {
   [RouteNames.USER_SETTINGS]: "appearance",
   [RouteNames.USER_SETTINGS_APPEARANCE]: "appearance",
   [RouteNames.USER_MODEL_CONNECTIONS]: "ai-models",
   [RouteNames.USER_PYTHON_ENVIRONMENT]: "python-environment",
   [RouteNames.USER_SETTINGS_FILE_ACCESS]: "file-access",
   [RouteNames.USER_SETTINGS_SAMPLE_DATA]: "sample-data"
};

const SettingsPage = () => {
   const { t } = useTranslation("settings");
   const navigate = useNavigate();
   const { currentRoute, getGeneralRoutePath } = useRoute();
   const siteConfig = useSiteConfigStore((state) => state.siteConfig);
   const features = useMemo(() => siteConfig?.features ?? [], [siteConfig]);

   const sections = useMemo<SettingsSectionDefinition[]>(() => {
      const items: SettingsSectionDefinition[] = [
         {
            key: "appearance",
            route: RouteNames.USER_SETTINGS_APPEARANCE,
            label: t("tabs.appearance"),
            content: () => <AppearanceSettingsSection />
         }
      ];
      if (features.includes(SiteFeature.MODEL_CONNECTIONS)) {
         items.push({
            key: "ai-models",
            route: RouteNames.USER_MODEL_CONNECTIONS,
            label: t("tabs.aiModels"),
            content: () => <ModelProvidersSection />
         });
      }
      if (features.includes(SiteFeature.PYTHON_ENVIRONMENT)) {
         items.push({
            key: "python-environment",
            route: RouteNames.USER_PYTHON_ENVIRONMENT,
            label: t("tabs.pythonEnvironment"),
            content: () => <PythonEnvironmentSection />
         });
      }
      if (features.includes(SiteFeature.LOCAL_MODE)) {
         items.push({
            key: "file-access",
            route: RouteNames.USER_SETTINGS_FILE_ACCESS,
            label: t("tabs.fileAccess"),
            content: () => <FileAccessSection />
         });
         items.push({
            key: "sample-data",
            route: RouteNames.USER_SETTINGS_SAMPLE_DATA,
            label: t("tabs.sampleData"),
            content: () => <SampleDataSection />
         });
      }
      return items;
   }, [features, t]);

   const requestedKey = currentRoute?.name
      ? ROUTE_TO_SECTION[currentRoute.name]
      : undefined;
   const activeKey = sections.some((section) => section.key === requestedKey)
      ? requestedKey
      : sections[0]?.key;

   return (
      <PageContainer
         title={t("title")}
         description={t("description")}
         routeName={RouteNames.USER_SETTINGS}
         showBreadcrumb={false}
         subContent={<span>{t("scopeNote")}</span>}
      >
         {sections.length === 1 ? (
            sections[0].content()
         ) : (
            <Tabs
               tabPosition="left"
               activeKey={activeKey}
               onChange={(key) => {
                  const section = sections.find((item) => item.key === key);
                  if (section) {
                     navigate(getGeneralRoutePath(section.route));
                  }
               }}
               items={sections.map((section) => ({
                  key: section.key,
                  label: section.label,
                  children: section.content()
               }))}
               destroyOnHidden
            />
         )}
      </PageContainer>
   );
};

export default SettingsPage;
