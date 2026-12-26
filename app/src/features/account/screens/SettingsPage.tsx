import PageContainer from "@/components/layout/PageContainer";
import FileAccessSection from "@/features/account/components/settings/FileAccessSection";
import ModelProvidersSection from "@/features/account/components/settings/ModelProvidersSection";
import PythonEnvironmentSection from "@/features/account/components/settings/PythonEnvironmentSection";
import { useRoute } from "@/hooks/useRoute";
import { RouteNames } from "@/types";
import { useSiteConfigStore } from "@kontext-tech/common";
import { SiteFeature } from "@kontext-tech/schema";
import { Empty, Tabs } from "antd";
import { useMemo, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";

type SettingsSectionKey = "ai-models" | "python-environment" | "file-access";

interface SettingsSectionDefinition {
   key: SettingsSectionKey;
   route: RouteNames;
   label: string;
   content: () => ReactNode;
}

const ROUTE_TO_SECTION: Partial<Record<RouteNames, SettingsSectionKey>> = {
   [RouteNames.USER_MODEL_CONNECTIONS]: "ai-models",
   [RouteNames.USER_PYTHON_ENVIRONMENT]: "python-environment",
   [RouteNames.USER_SETTINGS_FILE_ACCESS]: "file-access"
};

const SettingsPage = () => {
   const navigate = useNavigate();
   const { currentRoute, getGeneralRoutePath } = useRoute();
   const siteConfig = useSiteConfigStore((state) => state.siteConfig);
   const features = useMemo(() => siteConfig?.features ?? [], [siteConfig]);

   const sections = useMemo<SettingsSectionDefinition[]>(() => {
      const items: SettingsSectionDefinition[] = [];
      if (features.includes(SiteFeature.MODEL_CONNECTIONS)) {
         items.push({
            key: "ai-models",
            route: RouteNames.USER_MODEL_CONNECTIONS,
            label: "AI Models",
            content: () => <ModelProvidersSection />
         });
      }
      if (features.includes(SiteFeature.PYTHON_ENVIRONMENT)) {
         items.push({
            key: "python-environment",
            route: RouteNames.USER_PYTHON_ENVIRONMENT,
            label: "Python Environment",
            content: () => <PythonEnvironmentSection />
         });
      }
      if (features.includes(SiteFeature.LOCAL_MODE)) {
         items.push({
            key: "file-access",
            route: RouteNames.USER_SETTINGS_FILE_ACCESS,
            label: "File Access",
            content: () => <FileAccessSection />
         });
      }
      return items;
   }, [features]);

   const requestedKey = currentRoute?.name
      ? ROUTE_TO_SECTION[currentRoute.name]
      : undefined;
   const activeKey = sections.some((section) => section.key === requestedKey)
      ? requestedKey
      : sections[0]?.key;

   return (
      <PageContainer
         title="Settings"
         description="Configure AI models, the Python runtime, and file access for this installation."
         routeName={RouteNames.USER_SETTINGS}
         showBreadcrumb={false}
         subContent={
            <span>
               These settings apply to this Kontext installation, not to a
               single project.
            </span>
         }
      >
         {sections.length === 0 ? (
            <Empty description="No settings are available in this deployment." />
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
