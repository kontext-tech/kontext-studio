import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { getLocale, setLocale as setI18nLocale } from "./i18n";
import type { Locale } from "./locales";

export interface UseLocaleResult {
   locale: Locale;
   setLocale: (locale: Locale) => Promise<void>;
}

/**
 * Subscribes the calling component to locale changes and exposes the active
 * locale plus a setter. `useTranslation` is called without a namespace on
 * purpose: it registers the language-change subscription that drives the
 * re-render.
 */
export function useLocale(): UseLocaleResult {
   useTranslation();
   const locale = getLocale();
   const changeLocale = useCallback(async (next: Locale) => {
      await setI18nLocale(next);
   }, []);

   return { locale, setLocale: changeLocale };
}
