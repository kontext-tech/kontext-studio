import { ThemeMode } from "./themeMode";
import {
   MoonOutlined,
   SunMoonOutlined,
   SunOutlined
} from "@kontext-tech/icons";
import { useTranslation } from "@kontext-tech/i18n";
import { Button, Dropdown } from "antd";
import type React from "react";
import { themeMenuItems } from "./themeMenuItems";
import { useTheme } from "./useTheme";

export interface ThemeSelectorProps {
   showText?: boolean;
   buttonStyle?: React.CSSProperties;
   labelPrefix?: string;
   placement?:
      "bottom" | "bottomLeft" | "bottomRight" | "top" | "topLeft" | "topRight";
}

function ThemeSelector({
   showText = false,
   buttonStyle,
   labelPrefix = "",
   placement = "bottomRight"
}: ThemeSelectorProps) {
   const { t } = useTranslation("common");
   const { themeMode, handleThemeModeChange } = useTheme();

   const menuItems = themeMenuItems(handleThemeModeChange);

   const getThemeIcon = () => {
      switch (themeMode) {
         case ThemeMode.System:
            return <SunMoonOutlined />;
         case ThemeMode.Dark:
            return <MoonOutlined />;
         case ThemeMode.Light:
         default:
            return <SunOutlined />;
      }
   };

   const getButtonText = () => {
      switch (themeMode) {
         case ThemeMode.Light:
            return t("theme.light");
         case ThemeMode.Dark:
            return t("theme.dark");
         case ThemeMode.System:
         default:
            return t("theme.system");
      }
   };

   return (
      <Dropdown
         menu={{ items: menuItems, selectedKeys: [themeMode] }}
         trigger={["click"]}
         placement={placement}
      >
         <Button
            type="text"
            title={t("theme.changeTheme")}
            icon={getThemeIcon()}
            style={{
               cursor: "pointer",
               display: "flex",
               alignItems: "center",
               gap: showText ? 8 : 0,
               ...buttonStyle
            }}
         >
            {showText && `${labelPrefix}${getButtonText()}`}
         </Button>
      </Dropdown>
   );
}

export default ThemeSelector;
