import {
   MoonOutlined,
   SunMoonOutlined,
   SunOutlined
} from "@kontext-tech/icons";
import { translate } from "@kontext-tech/i18n";
import type { MenuProps } from "antd";
import { ThemeMode } from "./themeMode";

/**
 * The three canonical theme menu entries (system/light/dark). Both the
 * `ThemeSelector` dropdown and app header submenus render from this so the
 * option set and icons cannot drift.
 */
export function themeMenuItems(
   handleThemeModeChange: (mode: ThemeMode) => void
): NonNullable<MenuProps["items"]> {
   return [
      {
         key: ThemeMode.System,
         icon: <SunMoonOutlined />,
         label: translate("common", "theme.syncWithSystem"),
         onClick: () => handleThemeModeChange(ThemeMode.System)
      },
      {
         key: ThemeMode.Light,
         icon: <SunOutlined />,
         label: translate("common", "theme.light"),
         onClick: () => handleThemeModeChange(ThemeMode.Light)
      },
      {
         key: ThemeMode.Dark,
         icon: <MoonOutlined />,
         label: translate("common", "theme.dark"),
         onClick: () => handleThemeModeChange(ThemeMode.Dark)
      }
   ];
}

/** Human label for a theme mode ("System" | "Light" | "Dark"). */
export function themeModeLabel(mode: ThemeMode): string {
   switch (mode) {
      case ThemeMode.System:
         return translate("common", "theme.system");
      case ThemeMode.Dark:
         return translate("common", "theme.dark");
      case ThemeMode.Light:
      default:
         return translate("common", "theme.light");
   }
}
