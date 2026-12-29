/**
 * Locales supported by the published user guide and docs capture.
 *
 * English is the source of truth. Every other locale mirrors the English
 * user-guide layout under `docs/<id>/user-guide/` and is optional per page:
 * pages without a localized source file fall back to the English page on the
 * docs site. Developer reference docs are English-only.
 *
 * Stories localize their generated guide captions through `translations`,
 * keyed by the locale's BCP-47 language tag (for example `"zh-CN"`).
 */
import path from "node:path";

import { docsDir } from "./lib/paths.mjs";

export const GUIDE_LOCALES = [
   {
      id: "en",
      lang: "en",
      label: "English",
      starlightKey: "root",
      sourceDir: "user-guide",
      routePrefix: "user-guide"
   },
   {
      id: "zh",
      lang: "zh-CN",
      label: "简体中文",
      starlightKey: "zh",
      sourceDir: "zh/user-guide",
      routePrefix: "zh/user-guide"
   }
];

export const DEFAULT_GUIDE_LOCALE = GUIDE_LOCALES[0];

export function getGuideLocale(idOrLang) {
   return GUIDE_LOCALES.find(
      (locale) =>
         locale.id === idOrLang ||
         locale.lang === idOrLang ||
         locale.starlightKey === idOrLang
   );
}

export function localizedGuideDir(locale) {
   return path.join(docsDir, ...locale.sourceDir.split("/"));
}

export function localizedGuideAssetsDir(locale) {
   return path.join(localizedGuideDir(locale), "assets");
}

export function localizedGuidePageFile(locale, slug) {
   return path.join(localizedGuideDir(locale), `${slug}.md`);
}

export function localizedGuideIndexFile(locale) {
   return path.join(localizedGuideDir(locale), "README.md");
}

export function getStoryTranslation(story, locale) {
   if (locale.id === DEFAULT_GUIDE_LOCALE.id) {
      return null;
   }

   return (
      story.translations?.[locale.lang] ??
      story.translations?.[locale.id] ??
      null
   );
}

/**
 * Return a story with localized captions applied. Handlers and selectors are
 * shared: localized captions translate the guide prose, while screenshots use
 * the app state the story drives. Unknown or missing translations fall back to
 * the English caption.
 */
export function localizeStory(story, locale) {
   if (locale.id === DEFAULT_GUIDE_LOCALE.id) {
      return story;
   }

   const translation = getStoryTranslation(story, locale);
   if (!translation) {
      return story;
   }

   const stepTranslations = translation.steps ?? {};
   return {
      ...story,
      caption: translation.caption ?? story.caption,
      steps: story.steps?.map((step) => {
         const stepTranslation = stepTranslations[step.id];
         return stepTranslation?.caption
            ? { ...step, caption: stepTranslation.caption }
            : step;
      })
   };
}

export function localizedStepCaption(story, step, locale) {
   if (locale.id === DEFAULT_GUIDE_LOCALE.id) {
      return step.caption;
   }

   const translation = getStoryTranslation(story, locale);
   return (
      translation?.steps?.[step.id]?.caption ??
      translation?.caption ??
      step.caption
   );
}
