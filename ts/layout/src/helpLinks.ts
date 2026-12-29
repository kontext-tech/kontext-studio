import {
   BookOutlined,
   FileTextOutlined,
   InfoCircleOutlined,
   UserOutlined
} from "@kontext-tech/icons";
import { getDocsUrl, getPlatformPageUrl } from "@kontext-tech/common/utils";
import { translate } from "@kontext-tech/i18n";
import type { MenuProps } from "antd/es/menu";
import React from "react";

export interface HelpLink {
   key: string;
   icon: React.ReactNode;
   label: string;
   url: string;
   description?: string;
}

export const getHelpLinks = (): HelpLink[] => [
   {
      key: "docs",
      icon: React.createElement(BookOutlined),
      label: translate("common", "help.docs"),
      url: getDocsUrl(),
      description: translate("common", "help.docsDescription")
   },
   {
      key: "about",
      icon: React.createElement(InfoCircleOutlined),
      label: translate("common", "help.about"),
      url: getPlatformPageUrl("about"),
      description: translate("common", "help.aboutDescription")
   },
   {
      key: "contact",
      icon: React.createElement(UserOutlined),
      label: translate("common", "help.contact"),
      url: getPlatformPageUrl("contact"),
      description: translate("common", "help.contactDescription")
   },
   {
      key: "license",
      icon: React.createElement(FileTextOutlined),
      label: translate("common", "help.license"),
      url: "https://github.com/kontext-tech/kontext-studio/blob/main/LICENSE",
      description: translate("common", "help.licenseDescription")
   },
   {
      key: "notices",
      icon: React.createElement(FileTextOutlined),
      label: translate("common", "help.notices"),
      url: "https://github.com/kontext-tech/kontext-studio/blob/main/THIRD_PARTY_NOTICES.md",
      description: translate("common", "help.noticesDescription")
   }
];

export const getHelpMenuItems = (): MenuProps["items"] =>
   getHelpLinks().map((link) => ({
      key: link.key,
      icon: link.icon,
      label: link.label,
      onClick: () => window.open(link.url, "_blank")
   }));
