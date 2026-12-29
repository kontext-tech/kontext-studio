import {
   MoonOutlined,
   SunMoonOutlined,
   SunOutlined
} from "@kontext-tech/icons";
import type React from "react";
import { ThemeMode } from "./themeMode";

export interface ThemeModeOption {
   value: ThemeMode;
   icon: React.ReactElement;
   menuLabelKey: "theme.syncWithSystem" | "theme.light" | "theme.dark";
   shortLabelKey: "theme.system" | "theme.light" | "theme.dark";
}

/** Canonical theme options shared by selectors, menus, and settings. */
export const THEME_MODE_OPTIONS: readonly ThemeModeOption[] = [
   {
      value: ThemeMode.System,
      icon: <SunMoonOutlined />,
      menuLabelKey: "theme.syncWithSystem",
      shortLabelKey: "theme.system"
   },
   {
      value: ThemeMode.Light,
      icon: <SunOutlined />,
      menuLabelKey: "theme.light",
      shortLabelKey: "theme.light"
   },
   {
      value: ThemeMode.Dark,
      icon: <MoonOutlined />,
      menuLabelKey: "theme.dark",
      shortLabelKey: "theme.dark"
   }
];

export function themeModeOption(mode: ThemeMode): ThemeModeOption {
   return (
      THEME_MODE_OPTIONS.find((option) => option.value === mode) ??
      THEME_MODE_OPTIONS[0]
   );
}
