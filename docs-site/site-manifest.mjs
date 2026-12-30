/**
 * Pages published from `docs/` by the docs site.
 *
 * The user guide is driven by `tools/docs-capture/pages.mjs`. Only durable
 * reference documents belong here: plans, decision records, and roadmaps stay
 * in the repository and are deliberately not published.
 */
import fs from "node:fs";

import {
   DEFAULT_GUIDE_LOCALE,
   GUIDE_LOCALES,
   localizedGuideIndexFile,
   localizedGuidePageFile
} from "../tools/docs-capture/locales.mjs";
import { useSiteTranslations } from "./i18n.mjs";
import {
   pageGroups,
   pages
} from "../tools/docs-capture/pages.mjs";

export const docsPreview = process.env.DOCS_PREVIEW === "true";

export const repoUrl =
   process.env.DOCS_REPO_URL ?? "https://github.com/kontext-tech/kontext-studio";

export function cleanUserGuideSlug(slug) {
   return slug.replace(/^\d+-/, "");
}

export const publishedUserGuidePages = pages
   .filter((page) => page.status === "published")
   .sort((a, b) => a.order - b.order);

function readMarkdownHeading(file) {
   const match = fs.readFileSync(file, "utf8").match(/^#\s+(.+)$/m);
   return match?.[1]?.trim();
}

/**
 * Resolve a user-guide page's title and summary for a locale.
 *
 * A page can declare `translations` metadata in `pages.mjs`; when the title is
 * not overridden there, the localized Markdown file's H1 is used. Missing
 * localized files and metadata fall back to English.
 */
export function userGuidePageMeta(page, locale) {
   const base = { title: page.title, summary: page.summary };
   if (locale.id === DEFAULT_GUIDE_LOCALE.id) {
      return base;
   }

   const translation =
      page.translations?.[locale.lang] ?? page.translations?.[locale.id];
   let title = translation?.title;
   if (!title) {
      const file = localizedGuidePageFile(locale, page.slug);
      if (fs.existsSync(file)) {
         title = readMarkdownHeading(file);
      }
   }

   return {
      title: title ?? base.title,
      summary: translation?.summary ?? base.summary
   };
}

export function userGuidePageTranslations(page) {
   const translations = {};
   for (const locale of GUIDE_LOCALES) {
      if (locale.id === DEFAULT_GUIDE_LOCALE.id) {
         continue;
      }
      const meta = userGuidePageMeta(page, locale);
      if (meta.title !== page.title) {
         translations[locale.lang] = meta.title;
      }
   }
   return translations;
}

export function userGuideGroupTranslations(group) {
   const translations = {};
   for (const locale of GUIDE_LOCALES) {
      if (locale.id === DEFAULT_GUIDE_LOCALE.id) {
         continue;
      }
      const label =
         group.translations?.[locale.lang] ?? group.translations?.[locale.id];
      if (label) {
         translations[locale.lang] = label;
      }
   }
   return translations;
}

const GUIDE_INDEX_DESCRIPTION =
   "Install Kontext, set up a profile, and work with projects, data sources, notebooks, and chats.";

export function guideIndexMeta(locale) {
   const t = useSiteTranslations(locale.lang);
   if (locale.id === DEFAULT_GUIDE_LOCALE.id) {
      return {
         title: "User guide",
         description: GUIDE_INDEX_DESCRIPTION
      };
   }

   const file = localizedGuideIndexFile(locale);
   return {
      title:
         (fs.existsSync(file) && readMarkdownHeading(file)) || "User guide",
      description: t("userGuideIndexDescription", GUIDE_INDEX_DESCRIPTION)
   };
}

export const userGuidePagesByGroup = pageGroups
   .map((group) => ({
      ...group,
      pages: publishedUserGuidePages.filter((page) => page.group === group.id)
   }))
   .filter((group) => group.pages.length > 0);

export const developerGroups = [
   { id: "architecture", label: "Architecture" },
   { id: "ai", label: "AI architecture" },
   { id: "notebook", label: "Notebook" },
   { id: "concepts", label: "Concepts" },
   { id: "reference-datasets", label: "Reference datasets" },
   { id: "workflows", label: "Repository workflows" }
];

export const developerDocs = [
   {
      source: "development/architecture.md",
      route: "develop/architecture",
      title: "Architecture overview",
      description:
         "The system map: layers, processes, data flow, and technology choices.",
      group: "architecture",
      order: 1
   },
   {
      source: "ai/ai-architecture.md",
      route: "develop/ai/ai-architecture",
      title: "AI architecture",
      description:
         "Agents, delegation, tools, and the SQL validation path behind Kontext's AI features.",
      group: "ai",
      order: 1
   },
   {
      source: "ai/agent-runtime.md",
      route: "develop/ai/agent-runtime",
      title: "Agent runtime architecture",
      description:
         "The in-repo runtime loop, provider model clients, wire events, and run-state persistence.",
      group: "ai",
      order: 2
   },
   {
      source: "ai/model-provider-configuration.md",
      route: "develop/ai/model-provider-configuration",
      title: "Model provider configuration",
      description:
         "Provider inputs, catalog defaults, and the neutral model runtime.",
      group: "ai",
      order: 3
   },
   {
      source: "ai/tool-results-schema.md",
      route: "develop/ai/tool-results-schema",
      title: "Tool result schemas",
      description:
         "The shared transport schema for tool results across TypeScript and Python.",
      group: "ai",
      order: 4
   },
   {
      source: "notebook/notebook-system.md",
      route: "develop/notebook/notebook-system",
      title: "Notebook system",
      description:
         "The block document model, package layout, and host integration contract.",
      group: "notebook",
      order: 1
   },
   {
      source: "development/environment.md",
      route: "develop/workflows/environment",
      title: "Environment reference",
      description:
         "Runtime environment variables, ownership, and security-sensitive settings.",
      group: "workflows",
      order: 1
   },
   {
      source: "development/generated-code.md",
      route: "develop/workflows/generated-code",
      title: "Generated code",
      description:
         "The committed API types and Python models, and how to regenerate them.",
      group: "workflows",
      order: 2
   },
   {
      source: "development/openapi-workflow.md",
      route: "develop/workflows/openapi-workflow",
      title: "OpenAPI workflow",
      description:
         "Refreshing and validating the tracked API specifications.",
      group: "workflows",
      order: 3
   },
   {
      source: "development/python-package-boundaries.md",
      route: "develop/workflows/python-package-boundaries",
      title: "Python package boundaries",
      description:
         "The Python package responsibility matrix and dependency rules.",
      group: "workflows",
      order: 4
   },
   {
      source: "development/releasing.md",
      route: "develop/workflows/releasing",
      title: "Releasing",
      description:
         "The app, wheel, TypeScript package, and docs publishing paths.",
      group: "workflows",
      order: 5
   },
   {
      source: "development/local-operations.md",
      route: "develop/workflows/local-operations",
      title: "Local operations",
      description:
         "Running the local stack, recovering launch tokens, and diagnosing common failures.",
      group: "workflows",
      order: 6
   },
   {
      source: "development/desktop-builds.md",
      route: "develop/workflows/desktop-builds",
      title: "Desktop builds",
      description:
         "Bundling CPython and the local runtime into the macOS app, and publishing DMGs.",
      group: "workflows",
      order: 7
   },
   {
      source: "development/map-data.md",
      route: "develop/workflows/map-data",
      title: "Map data",
      description:
         "The map chart's TopoJSON pipeline, bundled and streamed levels, and the Australia-only boundary policy.",
      group: "workflows",
      order: 8
   },
   {
      source: "development/security-model.md",
      route: "develop/concepts/security-model",
      title: "Security and trust model",
      description:
         "Launch tokens, Host/Origin guards, JWTs, confinement, and residual risk.",
      group: "concepts",
      order: 1
   },
   {
      source: "development/authorization.md",
      route: "develop/concepts/authorization",
      title: "Authorization and permissions",
      description:
         "Claims, project roles, feature gates, and the permission map.",
      group: "concepts",
      order: 2
   },
   {
      source: "reference/synthetic-banking-test-dataset/overview.md",
      route: "develop/reference/synthetic-banking-test-dataset/overview",
      title: "Synthetic Banking Test Dataset",
      description:
         "Synthetic banking test dataset for testing and evaluation, profiles, scope, and quick start.",
      group: "reference-datasets",
      order: 1
   },
   {
      source: "reference/synthetic-banking-test-dataset/schema.md",
      route: "develop/reference/synthetic-banking-test-dataset/schema",
      title: "Synthetic banking test dataset schema",
      description:
         "DuckDB schema domains, core relationships, conventions, and inspection queries.",
      group: "reference-datasets",
      order: 2
   },
   {
      source: "reference/synthetic-banking-test-dataset/reference-data.md",
      route: "develop/reference/synthetic-banking-test-dataset/reference-data",
      title: "Geography and reference data",
      description:
         "ASGS Edition 4 hierarchy, ERP and postcode caveats, synthetic seeds, and rebuilds.",
      group: "reference-datasets",
      order: 3
   },
   {
      source: "reference/synthetic-banking-test-dataset/generation.md",
      route: "develop/reference/synthetic-banking-test-dataset/generation",
      title: "Generating the synthetic banking test dataset",
      description:
         "Deterministic generation, validation, release publishing, and the first-run sample project.",
      group: "reference-datasets",
      order: 4
   },
   {
      source: "reference/synthetic-banking-test-dataset/calibration.md",
      route: "develop/reference/synthetic-banking-test-dataset/calibration",
      title: "Synthetic banking test dataset calibration and realism",
      description:
         "Calibration targets, provenance, tiers, and scope boundaries.",
      group: "reference-datasets",
      order: 5
   },
   {
      source: "reference/synthetic-banking-test-dataset/evaluation.md",
      route: "develop/reference/synthetic-banking-test-dataset/evaluation",
      title: "Evaluating data agents on synthetic banking test data",
      description:
         "SQL, Python, and predictive-modeling evaluation tracks, runner commands, and metric scope.",
      group: "reference-datasets",
      order: 6
   }
];

export const developerPagesByGroup = developerGroups
   .map((group) => ({
      ...group,
      docs: developerDocs
         .filter((doc) => doc.group === group.id)
         .sort((a, b) => a.order - b.order)
   }))
   .filter((group) => group.docs.length > 0);
