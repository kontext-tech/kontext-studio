import type { TOptions } from "i18next";
import { i18n } from "./i18n";

export type TranslateOptions = TOptions;

/**
 * Non-React translation helper for services, stores, and pure utilities.
 * React components should use `useTranslation` so they re-render when the
 * active locale changes.
 */
export function translate(
   namespace: string,
   key: string,
   options?: TranslateOptions
): string {
   return i18n.t(key, { ...options, ns: namespace }) as string;
}
