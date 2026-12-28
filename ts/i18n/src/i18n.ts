import dayjs from "dayjs";
import "dayjs/locale/zh-cn";
import i18next from "i18next";
import { initReactI18next } from "react-i18next";
import {
   DEFAULT_LOCALE,
   LOCALE_STORAGE_KEY,
   SUPPORTED_LOCALES,
   isSupportedLocale,
   normalizeLocale,
   resolveInitialLocale,
   type Locale
} from "./locales";
import { NAMESPACES, resources } from "./resources";

/**
 * Initialized i18next singleton shared by every Kontext package and React
 * root. Using the default instance (rather than a provider-scoped instance)
 * keeps `useTranslation` working inside isolated React roots such as notebook
 * block portals without threading a provider through each one.
 */
export const i18n = i18next;

const DAYJS_LOCALES: Record<Locale, string> = {
   "en": "en",
   "zh-CN": "zh-cn"
};

export function applyDocumentLocale(locale: Locale): void {
   dayjs.locale(DAYJS_LOCALES[locale]);

   if (typeof document !== "undefined") {
      document.documentElement.lang = locale;
   }
}

const initialLocale = resolveInitialLocale();

void i18n.use(initReactI18next).init({
   resources,
   lng: initialLocale,
   fallbackLng: DEFAULT_LOCALE,
   supportedLngs: [...SUPPORTED_LOCALES],
   ns: [...NAMESPACES],
   defaultNS: "common",
   fallbackNS: "common",
   interpolation: { escapeValue: false },
   // Some headings split into fragments where a locale intentionally has no
   // trailing text (e.g. English `newChat.headingTrail`). i18next v27 returns
   // the key for empty translations by default; keep empty strings empty.
   returnEmptyString: true,
   initAsync: false,
   react: { useSuspense: false }
});

applyDocumentLocale(initialLocale);

i18n.on("languageChanged", (language) => {
   applyDocumentLocale(normalizeLocale(language));
});

export function getLocale(): Locale {
   return normalizeLocale(i18n.resolvedLanguage ?? i18n.language);
}

export async function setLocale(locale: Locale): Promise<void> {
   if (!isSupportedLocale(locale)) {
      return;
   }

   try {
      if (typeof window !== "undefined") {
         window.localStorage.setItem(LOCALE_STORAGE_KEY, locale);
      }
   } catch {
      // Storage may be unavailable (private browsing, restricted webviews).
   }

   if (getLocale() === locale) {
      applyDocumentLocale(locale);
      return;
   }

   await i18n.changeLanguage(locale);
}
