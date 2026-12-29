import { useLocale } from "@kontext-tech/i18n";
import { LoadingOutlined } from "@kontext-tech/icons";
import { ServiceProvider } from "@kontext-tech/app-runtime/context";
import { useTheme } from "@kontext-tech/theme";
import { useSiteConfigStore } from "@kontext-tech/common";
import { App as AntdApp, ConfigProvider } from "antd";
import antdEnUS from "antd/locale/en_US";
import antdZhCN from "antd/locale/zh_CN";
import { type ReactNode, useEffect } from "react";
import { Outlet } from "react-router-dom";
import { useApiErrorHandler } from "@/hooks/useApiErrorHandler";

/**
 * Mounts the app's concrete API error handler. Must render *inside*
 * `<AntdApp>`: the handler resolves antd's message/modal context, and the
 * provider element this wraps sits above every route that consumes services.
 */
const ApiErrorHandlerMount = ({ children }: { children: ReactNode }) => {
   const apiErrorHandler = useApiErrorHandler();
   return (
      <ServiceProvider errorHandler={apiErrorHandler}>
         {children}
      </ServiceProvider>
   );
};

const ANTD_LOCALES = {
   "en": antdEnUS,
   "zh-CN": antdZhCN
} as const;

const AppRoot = () => {
   const { locale } = useLocale();
   const { themeConfig } = useTheme();

   useEffect(() => {
      void useSiteConfigStore.getState().fetchSiteConfig();
   }, []);

   return (
      <ConfigProvider
         locale={ANTD_LOCALES[locale]}
         theme={{
            ...themeConfig,
            hashed: false
         }}
         spin={{
            indicator: <LoadingOutlined spin />
         }}
      >
         <AntdApp>
            <ApiErrorHandlerMount>
               <Outlet />
            </ApiErrorHandlerMount>
         </AntdApp>
      </ConfigProvider>
   );
};

export default AppRoot;
