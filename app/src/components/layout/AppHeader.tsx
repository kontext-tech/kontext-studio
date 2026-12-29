import { useUser } from "@kontext-tech/identity";
import { getAppUrl } from "@kontext-tech/common/utils";
import { MenuOutlined, QuestionCircleOutlined } from "@kontext-tech/icons";
import { useTranslation } from "@kontext-tech/i18n";
import { getHelpMenuItems } from "@kontext-tech/layout";
import { ThemeSelector } from "@kontext-tech/theme";
import { Button, Dropdown, Flex, Layout, theme } from "antd";
import LanguageSelector from "./LanguageSelector";
import UserNav from "./UserNav";

const { Header } = Layout;

interface AppHeaderProps {
   collapsed: boolean;
   setCollapsed: (collapsed: boolean) => void;
   isSmallScreen?: boolean;
   toggleDrawer?: () => void;
   siteLogo: string;
   smallLogo?: string;
}

const AppHeader = ({
   collapsed,
   setCollapsed,
   isSmallScreen = false,
   toggleDrawer = () => {},
   siteLogo,
   smallLogo
}: AppHeaderProps) => {
   const { useToken } = theme;
   const { token } = useToken();
   const { t } = useTranslation("shell");
   const { isAuthenticated, user } = useUser();

   const helpMenuItems = getHelpMenuItems() ?? [];

   return (
      <>
         <Header
            style={{
               padding: "0 16px",
               background: token.colorBgContainer,
               position: "sticky",
               top: 0,
               zIndex: 1000,
               display: "flex",
               alignItems: "center",
               width: "100%",
               height: 56, // Explicitly set height to match LAYOUT.HEADER_HEIGHT
               borderBottom: `1px solid ${token.colorBorder}`,
               boxShadow: "0 2px 8px rgba(0,0,0,0.06)"
            }}
         >
            {isSmallScreen ? (
               <Button
                  type="text"
                  icon={<MenuOutlined />}
                  aria-label={t("header.openNavigationDrawer")}
                  onClick={toggleDrawer}
               />
            ) : (
               <Button
                  type="text"
                  icon={<MenuOutlined />}
                  aria-label={t("header.toggleNavigationMenu")}
                  onClick={() => setCollapsed(!collapsed)}
               />
            )}

            <a
               href={getAppUrl()}
               style={{
                  display: "flex",
                  alignItems: "center",
                  marginRight: "16px"
               }}
            >
               <img
                  src={
                     isSmallScreen
                        ? (smallLogo ?? siteLogo)
                        : collapsed && smallLogo
                          ? smallLogo
                          : siteLogo
                  }
                  alt={t("header.logoAlt")}
                  style={{
                     width: isSmallScreen
                        ? "32px"
                        : collapsed && smallLogo
                          ? "32px"
                          : "180px",
                     height: "auto",
                     marginLeft: "8px"
                  }}
               />
            </a>

            <Flex align="center" gap="small" style={{ marginLeft: "auto" }}>
               <Dropdown menu={{ items: helpMenuItems }} trigger={["click"]}>
                  <Button
                     type="text"
                     icon={<QuestionCircleOutlined />}
                     aria-label={t("header.openHelpMenu")}
                     style={{ cursor: "pointer" }}
                  />
               </Dropdown>
               <LanguageSelector />
               <ThemeSelector />
               <UserNav
                  key={`${isAuthenticated}-${user?.id || "anonymous"}`}
                  includeNavigationItems={false}
               />
            </Flex>
         </Header>
      </>
   );
};

export default AppHeader;
