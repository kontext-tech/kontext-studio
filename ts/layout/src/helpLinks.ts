import {
   BookOutlined,
   FileTextOutlined,
   InfoCircleOutlined,
   UserOutlined
} from "@kontext-tech/icons";
import { getDocsUrl, getPlatformPageUrl } from "@kontext-tech/common/utils";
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
      label: "Docs",
      url: getDocsUrl(),
      description: "Read the documentation and guides"
   },
   {
      key: "about",
      icon: React.createElement(InfoCircleOutlined),
      label: "About",
      url: getPlatformPageUrl("about"),
      description: "Learn more about Kontext"
   },
   {
      key: "contact",
      icon: React.createElement(UserOutlined),
      label: "Contact",
      url: getPlatformPageUrl("contact"),
      description: "Contact the Kontext team"
   },
   {
      key: "license",
      icon: React.createElement(FileTextOutlined),
      label: "License",
      url: "https://github.com/kontext-tech/kontext-studio/blob/main/LICENSE",
      description: "Kontext Studio is released under the MIT License"
   },
   {
      key: "notices",
      icon: React.createElement(FileTextOutlined),
      label: "Third-party notices",
      url: "https://github.com/kontext-tech/kontext-studio/blob/main/THIRD_PARTY_NOTICES.md",
      description: "Open-source licenses for packages used by Kontext Studio"
   }
];

export const getHelpMenuItems = (): MenuProps["items"] =>
   getHelpLinks().map((link) => ({
      key: link.key,
      icon: link.icon,
      label: link.label,
      onClick: () => window.open(link.url, "_blank")
   }));
