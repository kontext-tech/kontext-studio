import { getLocale } from "./i18n";

const numberFormatterCache = new Map<string, Intl.NumberFormat>();

export function formatNumber(
   value: number,
   options?: Intl.NumberFormatOptions
): string {
   const locale = getLocale();
   const cacheKey = `${locale}:${JSON.stringify(options ?? {})}`;
   let formatter = numberFormatterCache.get(cacheKey);

   if (!formatter) {
      formatter = new Intl.NumberFormat(locale, options);
      numberFormatterCache.set(cacheKey, formatter);
   }

   return formatter.format(value);
}

export function formatDateTime(
   value: Date | string | number,
   options?: Intl.DateTimeFormatOptions
): string {
   const date = value instanceof Date ? value : new Date(value);

   if (Number.isNaN(date.getTime())) {
      return String(value);
   }

   return new Intl.DateTimeFormat(getLocale(), options).format(date);
}
