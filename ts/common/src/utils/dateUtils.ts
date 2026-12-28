import { getLocale, type Locale } from "@kontext-tech/i18n";
import { formatDistanceToNow } from "date-fns";
import { enUS, zhCN, type Locale as DateFnsLocale } from "date-fns/locale";

const DATE_FNS_LOCALES: Record<Locale, DateFnsLocale> = {
   "en": enUS,
   "zh-CN": zhCN
};

/**
 * Date formatting utilities for Kontext
 * Centralized date utilities to be used across all packages
 */

/**
 * Formats a date as a "time ago" string (e.g., "5 minutes ago", "2 days ago")
 * Using UTC time to ensure consistent calculation regardless of user's timezone
 * @param date The date to format, can be a Date object or string
 * @returns A string representing time elapsed since the provided date
 */
export function formatTimeAgo(date: string | Date | undefined): string {
   if (!date) return "";
   return formatDistanceToNow(new Date(date), {
      addSuffix: true,
      locale: DATE_FNS_LOCALES[getLocale()]
   });
}
