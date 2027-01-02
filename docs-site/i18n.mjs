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
      productOverviewUrl: "https://kontext.tech/zh",
      contact: "联系我们",
      contactUrl: "https://kontext.tech/zh/contact"
   }
};

const HOME_STRINGS = {
   en: {
      pageTitle: "Home",
      description:
         "Kontext Studio is an open-source, local-first AI analyst that keeps data under your control. Ask questions and inspect or re-run the SQL, Python, charts, and notebooks behind every answer.",
      heroTitle: "Kontext Studio Docs",
      tagline:
         "Open-source, local-first AI analysis that keeps data under your control. Ask your data. Keep the proof.",
      getStarted: "Get started",
      readUserGuide: "Read the user guide",
      userGuide: "User guide",
      developerGuide: "Developer guide",
      productOverview: "Product overview",
      productOverviewUrl: "https://kontext.tech/",
      quickstartTitle: "Run it on your machine in two commands.",
      quickstartBody:
         "Install from PyPI, start the local server, and open the workspace. Your files, project database, and kernels stay on your machine.",
      installGuide: "Read the install guide",
      terminalAria: "Terminal commands",
      docsTitle: "Documentation",
      userGuideDesc:
         "Install Kontext, connect data, work with notebooks, and chat with agents.",
      developerGuideDesc:
         "Architecture, AI runtime, and repository workflows (English).",
      productOverviewDesc:
         "Features and the local-first design on kontext.tech.",
      topicsTitle: "Explore the guide",
      topicsDescription: "Start with the workflows people use most.",
      demoTitle: "See it in action",
      demoDescription:
         "Run a query, refine it in Python, and chart the result with every step saved.",
      videoAlt: "A chat answer beside the notebook and map chart it produced",
      demoCaption:
         "Run a query, refine it in Python, and chart the result as a color-coded map of customers by Australian state, using the bundled synthetic banking dataset.",
      previewBanner:
         "Preview: Kontext Studio launches soon. Install commands will work once the package is published."
   },
   "zh-CN": {
      pageTitle: "首页",
      description:
         "Kontext Studio 是一款开源、本地优先的 AI 分析师，让数据由您掌控。用自然语言提问，并检查或重新运行每个答案背后的 SQL、Python、图表和笔记本。",
      heroTitle: "Kontext Studio 文档",
      tagline:
         "开源、本地优先，让数据由您掌控。向您的数据提问，保留可验证的依据。",
      getStarted: "快速开始",
      readUserGuide: "阅读用户指南",
      userGuide: "用户指南",
      developerGuide: "开发者指南",
      productOverview: "产品概览",
      productOverviewUrl: "https://kontext.tech/zh",
      quickstartTitle: "两条命令即可在您的机器上运行。",
      quickstartBody:
         "从 PyPI 安装，启动本地服务器并打开工作区。您的文件、项目数据库和内核都保留在您的机器上。",
      installGuide: "阅读安装指南",
      terminalAria: "终端命令",
      docsTitle: "文档",
      userGuideDesc: "安装 Kontext、连接数据、使用笔记本并与智能体对话。",
      developerGuideDesc: "架构、AI 运行时与仓库工作流（英文文档）。",
      productOverviewDesc: "在 kontext.tech 上了解产品功能与本地优先设计。",
      topicsTitle: "常用指南",
      topicsDescription: "从最常用的工作流开始。",
      demoTitle: "实际效果",
      demoDescription:
         "运行查询并在 Python 中进一步处理，每个步骤和图表都会保存下来。",
      videoAlt: "对话回答及其生成的笔记本和地图图表",
      demoCaption:
         "使用内置的合成银行测试数据集，运行查询，在 Python 中进一步处理，并将结果绘制为澳大利亚各州客户数量的彩色地图。",
      previewBanner:
         "预览：Kontext Studio 即将发布。软件包发布后即可使用安装命令。"
   }
};

/** Localized strings for the generated docs-site home page. */
export function homeStrings(locale) {
   return {
      ...HOME_STRINGS.en,
      ...(HOME_STRINGS[locale.lang] ?? {})
   };
}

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
