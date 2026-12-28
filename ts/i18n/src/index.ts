export { formatDateTime, formatNumber } from "./format";
export { applyDocumentLocale, getLocale, i18n, setLocale } from "./i18n";
export {
   DEFAULT_LOCALE,
   LOCALE_OPTIONS,
   LOCALE_STORAGE_KEY,
   SUPPORTED_LOCALES,
   isSupportedLocale,
   matchLocale,
   normalizeLocale,
   resolveInitialLocale,
   type Locale,
   type LocaleOption
} from "./locales";
export { NAMESPACES, resources } from "./resources";
export { translate, type TranslateOptions } from "./translate";
export { useLocale, type UseLocaleResult } from "./useLocale";
export { Trans, useTranslation } from "react-i18next";
