/**
 * Docs-site locale configuration and custom UI translations.
 *
 * Starlight supplies its own built-in translations for localized UI chrome.
 * This module covers the custom pieces the site renders itself (currently the
 * site footer and sidebar section labels) and derives the Starlight locale
 * table from the shared guide locale registry.
 */
import {
   DEFAULT_GUIDE_LOCALE,
   GUIDE_LOCALES
} from "../tools/docs-capture/locales.mjs";

export const STARLIGHT_LOCALES = Object.fromEntries(
   GUIDE_LOCALES.map((locale) => [
      locale.starlightKey,
      { label: locale.label, lang: locale.lang }
   ])
);

export const STARLIGHT_DEFAULT_LOCALE = DEFAULT_GUIDE_LOCALE.starlightKey;

const UI_STRINGS = {
   "zh-CN": {
      home: "首页",
      userGuide: "用户指南",
      overview: "概览",
      userGuideIndexDescription:
         "安装 Kontext、设置个人资料，并使用项目、数据源、笔记本和对话。",
      siteLinks: "站点链接",
      productOverview: "产品概览",
      contact: "联系我们"
   }
};

/** Starlight sidebar `translations` map for a custom navigation label. */
export function navTranslations(key) {
   const translations = {};
   for (const [lang, strings] of Object.entries(UI_STRINGS)) {
      if (strings[key]) {
         translations[lang] = strings[key];
      }
   }
   return translations;
}

/** Translator for custom docs-site components, keyed by Starlight lang. */
export function useSiteTranslations(lang) {
   const strings = UI_STRINGS[lang] ?? {};
   return (key, fallback) => strings[key] ?? fallback;
}
