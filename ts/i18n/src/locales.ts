export const SUPPORTED_LOCALES = ["en", "zh-CN"] as const;

export type Locale = (typeof SUPPORTED_LOCALES)[number];

export const DEFAULT_LOCALE: Locale = "en";

export const LOCALE_STORAGE_KEY = "kontext.locale";

export interface LocaleOption {
   value: Locale;
   /** Native display name, shown in language pickers regardless of UI locale. */
   label: string;
   shortLabel: string;
}

export const LOCALE_OPTIONS: readonly LocaleOption[] = [
   { value: "en", label: "English", shortLabel: "EN" },
   { value: "zh-CN", label: "简体中文", shortLabel: "中文" }
];

export function isSupportedLocale(value: unknown): value is Locale {
   return (
      typeof value === "string" &&
      (SUPPORTED_LOCALES as readonly string[]).includes(value)
   );
}

/**
 * Maps a BCP 47 tag (or a bare language code) to a supported locale.
 *
 * Every Chinese variant currently resolves to Simplified Chinese: this is the
 * only Chinese catalog we ship, and falling back to English would be worse for
 * zh-TW/zh-HK users than serving Simplified text.
 */
export function matchLocale(tag: string | null | undefined): Locale | null {
   if (!tag) {
      return null;
   }

   const normalized = tag.trim().toLowerCase().replace(/_/g, "-");

   if (!normalized) {
      return null;
   }

   if (normalized === "zh" || normalized.startsWith("zh-")) {
      return "zh-CN";
   }

   if (normalized === "en" || normalized.startsWith("en-")) {
      return "en";
   }

   return null;
}

export function normalizeLocale(value: string | null | undefined): Locale {
   if (isSupportedLocale(value)) {
      return value;
   }

   return matchLocale(value) ?? DEFAULT_LOCALE;
}

function readStoredLocale(): Locale | null {
   if (typeof window === "undefined") {
      return null;
   }

   try {
      const stored = window.localStorage.getItem(LOCALE_STORAGE_KEY);

      if (!stored) {
         return null;
      }

      let candidate = stored;

      try {
         const parsed: unknown = JSON.parse(stored);
         if (typeof parsed === "string") {
            candidate = parsed;
         }
      } catch {
         // Plain (non-JSON) values are accepted as-is.
      }

      return isSupportedLocale(candidate) ? candidate : matchLocale(candidate);
   } catch {
      return null;
   }
}

export function resolveInitialLocale(): Locale {
   const stored = readStoredLocale();

   if (stored) {
      return stored;
   }

   if (typeof navigator !== "undefined") {
      const candidates = navigator.languages?.length
         ? navigator.languages
         : [navigator.language];

      for (const candidate of candidates) {
         const matched = matchLocale(candidate);

         if (matched) {
            return matched;
         }
      }
   }

   return DEFAULT_LOCALE;
}
