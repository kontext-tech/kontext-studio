import { translate } from "@kontext-tech/i18n";
import type { MenuProps } from "antd";
import { ThemeMode } from "./themeMode";
import { THEME_MODE_OPTIONS, themeModeOption } from "./themeModeOptions";

/**
 * The three canonical theme menu entries (system/light/dark). Both the
 * `ThemeSelector` dropdown and app header submenus render from this so the
 * option set and icons cannot drift.
 */
export function themeMenuItems(
   handleThemeModeChange: (mode: ThemeMode) => void
): NonNullable<MenuProps["items"]> {
   return THEME_MODE_OPTIONS.map(({ value, icon, menuLabelKey }) => ({
      key: value,
      icon,
      label: translate("common", menuLabelKey),
      onClick: () => handleThemeModeChange(value)
   }));
}

/** Human label for a theme mode ("System" | "Light" | "Dark"). */
export function themeModeLabel(mode: ThemeMode): string {
   return translate("common", themeModeOption(mode).shortLabelKey);
}
