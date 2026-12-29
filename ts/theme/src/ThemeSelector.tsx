import { useTranslation } from "@kontext-tech/i18n";
import { Button, Dropdown } from "antd";
import type React from "react";
import { themeMenuItems } from "./themeMenuItems";
import { themeModeOption } from "./themeModeOptions";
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
   const activeOption = themeModeOption(themeMode);

   return (
      <Dropdown
         menu={{ items: menuItems, selectedKeys: [themeMode] }}
         trigger={["click"]}
         placement={placement}
      >
         <Button
            type="text"
            title={t("theme.changeTheme")}
            icon={activeOption.icon}
            style={{
               cursor: "pointer",
               display: "flex",
               alignItems: "center",
               gap: showText ? 8 : 0,
               ...buttonStyle
            }}
         >
            {showText && `${labelPrefix}${t(activeOption.shortLabelKey)}`}
         </Button>
      </Dropdown>
   );
}

export default ThemeSelector;
