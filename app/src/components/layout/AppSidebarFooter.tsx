import { useLogoutAction } from "@/hooks/useLogoutAction";
import {
   DownOutlined,
   GlobalOutlined,
   LogoutOutlined,
   QuestionCircleOutlined,
   SunMoonOutlined
} from "@kontext-tech/icons";
import {
   LOCALE_OPTIONS,
   translate,
   useLocale,
   useTranslation
} from "@kontext-tech/i18n";
import { UserAvatar, useUser } from "@kontext-tech/identity";
import { SidebarFooter, getHelpMenuItems } from "@kontext-tech/layout";
import { useSiteConfigStore } from "@kontext-tech/common";
import { getUserMenuItems } from "@/utils/menuUtils";
import {
   themeMenuItems as buildThemeMenuItems,
   themeModeLabel,
   useTheme
} from "@kontext-tech/theme";
import {
   Button,
   Dropdown,
   Flex,
   Tooltip,
   Typography,
   theme,
   type MenuProps
} from "antd";
import { useMemo } from "react";
import { useNavigate } from "react-router-dom";

interface AppSidebarFooterProps {
   collapsed: boolean;
}

const AppSidebarFooter = ({ collapsed }: AppSidebarFooterProps) => {
   const { token } = theme.useToken();
   const navigate = useNavigate();
   const { user } = useUser();
   const { t } = useTranslation("shell");
   const { locale, setLocale } = useLocale();
   const { themeMode, handleThemeModeChange } = useTheme();
   const siteConfig = useSiteConfigStore((state) => state.siteConfig);
   const helpMenuItems = getHelpMenuItems();

   const routeMenuItems = useMemo(
      () => getUserMenuItems(navigate, siteConfig, t),
      [navigate, siteConfig, t]
   );
   const displayName = user
      ? `${user.firstName ?? ""} ${user.lastName ?? ""}`.trim() || user.email
      : "";

   const handleLogout = useLogoutAction();

   const themeLabel = themeModeLabel(themeMode);
   const themeMenuOptions = buildThemeMenuItems(handleThemeModeChange);
   const currentLocale =
      LOCALE_OPTIONS.find((option) => option.value === locale) ??
      LOCALE_OPTIONS[0];
   const languageMenuOptions = useMemo(
      () =>
         LOCALE_OPTIONS.map((option) => ({
            key: option.value,
            label: option.label,
            onClick: () => {
               void setLocale(option.value);
            }
         })),
      [setLocale]
   );

   const avatarMenuItems = useMemo<MenuProps["items"]>(
      () => [
         user
            ? {
                 key: "user-summary",
                 disabled: true,
                 label: (
                    <Flex vertical gap={0} style={{ minWidth: 220 }}>
                       <Typography.Text strong>{displayName}</Typography.Text>
                       <Typography.Text type="secondary">
                          {user.email}
                       </Typography.Text>
                    </Flex>
                 )
              }
            : null,
         { type: "divider" },
         ...routeMenuItems,
         { type: "divider" },
         {
            key: "help",
            icon: <QuestionCircleOutlined />,
            label: t("sidebar.help"),
            children: helpMenuItems ?? []
         },
         {
            key: "language",
            icon: <GlobalOutlined />,
            label: translate("shell", "sidebar.language", {
               language: currentLocale.label
            }),
            children: languageMenuOptions
         },
         {
            key: "theme",
            icon: <SunMoonOutlined />,
            label: translate("common", "theme.label", { mode: themeLabel }),
            children: themeMenuOptions
         },
         { type: "divider" },
         {
            key: "logout",
            icon: <LogoutOutlined />,
            label: t("sidebar.signOut"),
            danger: true,
            onClick: () => void handleLogout()
         }
      ],
      [
         currentLocale.label,
         displayName,
         handleLogout,
         helpMenuItems,
         languageMenuOptions,
         routeMenuItems,
         t,
         themeLabel,
         themeMenuOptions,
         user
      ]
   );

   const avatarTrigger = user ? (
      <Button
         type="text"
         title={collapsed ? t("sidebar.openAccountMenu") : undefined}
         style={{
            width: collapsed ? 48 : "100%",
            minWidth: collapsed ? 48 : undefined,
            height: collapsed ? 48 : "auto",
            padding: collapsed ? 0 : 8,
            display: "flex",
            alignItems: "center",
            justifyContent: collapsed ? "center" : "flex-start",
            borderRadius: 12
         }}
      >
         <Flex
            align="center"
            gap={12}
            style={{ width: collapsed ? "auto" : "100%", minWidth: 0 }}
         >
            <UserAvatar user={user} size={collapsed ? "default" : "large"} />
            {!collapsed && (
               <>
                  <Flex
                     vertical
                     style={{ minWidth: 0, flex: 1, textAlign: "left" }}
                  >
                     <Typography.Text strong ellipsis>
                        {displayName}
                     </Typography.Text>
                     <Typography.Text
                        type="secondary"
                        ellipsis
                        style={{ fontSize: 12 }}
                     >
                        {user.email}
                     </Typography.Text>
                  </Flex>
                  <DownOutlined
                     style={{
                        color: token.colorTextTertiary,
                        flex: "0 0 auto"
                     }}
                  />
               </>
            )}
         </Flex>
      </Button>
   ) : null;

   return (
      <div
         style={{
            borderTop: `1px solid ${token.colorBorderSecondary}`,
            background: token.colorBgContainer
         }}
      >
         {user && avatarTrigger && (
            <div style={{ padding: collapsed ? "8px 6px" : "8px 12px 12px" }}>
               <Dropdown
                  menu={{ items: avatarMenuItems }}
                  trigger={["click"]}
                  placement="topRight"
               >
                  {collapsed ? (
                     <Tooltip
                        placement="right"
                        title={t("sidebar.openAccountMenu")}
                     >
                        <div
                           style={{
                              display: "flex",
                              justifyContent: "center"
                           }}
                        >
                           {avatarTrigger}
                        </div>
                     </Tooltip>
                  ) : (
                     <div>{avatarTrigger}</div>
                  )}
               </Dropdown>
            </div>
         )}

         <SidebarFooter collapsed={collapsed} />
      </div>
   );
};

export default AppSidebarFooter;
