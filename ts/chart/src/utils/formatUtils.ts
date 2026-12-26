import type { NumberFormat } from "@kontext-tech/schema";

const DEFAULT_SIGNIFICANT_DIGITS = 3;
const SMALL_NUMBER_THRESHOLD = 0.01;
const SCIENTIFIC_UPPER_BOUND = 1e15;
const SCIENTIFIC_LOWER_BOUND = 1e-4;

type ForcedFormat = "thousands" | "millions" | "billions";

const FORCED_UNITS: Record<ForcedFormat, { divisor: number; symbol: string }> =
   {
      thousands: { divisor: 1e3, symbol: "K" },
      millions: { divisor: 1e6, symbol: "M" },
      billions: { divisor: 1e9, symbol: "B" }
   };

const SHORT_UNITS = [
   { value: 1e12, symbol: "T" },
   { value: 1e9, symbol: "B" },
   { value: 1e6, symbol: "M" },
   { value: 1e3, symbol: "K" }
] as const;

const formatterCache = new Map<string, Intl.NumberFormat>();

function cachedFormatter(
   key: string,
   create: () => Intl.NumberFormat
): Intl.NumberFormat {
   let formatter = formatterCache.get(key);
   if (!formatter) {
      formatter = create();
      formatterCache.set(key, formatter);
   }
   return formatter;
}

function compactFormatter(significantDigits: number): Intl.NumberFormat {
   return cachedFormatter(
      `compact:${significantDigits}`,
      () =>
         new Intl.NumberFormat(undefined, {
            notation: "compact",
            compactDisplay: "short",
            maximumSignificantDigits: significantDigits
         })
   );
}

function scientificFormatter(significantDigits: number): Intl.NumberFormat {
   return cachedFormatter(
      `scientific:${significantDigits}`,
      () =>
         new Intl.NumberFormat(undefined, {
            notation: "scientific",
            maximumSignificantDigits: significantDigits
         })
   );
}

function scaledFormatter(significantDigits: number): Intl.NumberFormat {
   return cachedFormatter(
      `scaled:${significantDigits}`,
      () =>
         new Intl.NumberFormat(undefined, {
            maximumSignificantDigits: significantDigits,
            useGrouping: false
         })
   );
}

function decimalFormatter(maxFractionDigits: number): Intl.NumberFormat {
   return cachedFormatter(
      `decimal:${maxFractionDigits}`,
      () =>
         new Intl.NumberFormat(undefined, {
            maximumFractionDigits: maxFractionDigits
         })
   );
}

function significantFormatter(significantDigits: number): Intl.NumberFormat {
   return cachedFormatter(
      `significant:${significantDigits}`,
      () =>
         new Intl.NumberFormat(undefined, {
            maximumSignificantDigits: significantDigits
         })
   );
}

function parseNumber(
   value: unknown
): { num: number } | { text: string } | null {
   if (value === null || value === undefined || value === "") return null;
   const num = Number(value);
   if (!Number.isFinite(num)) return { text: String(value) };
   return { num };
}

function formatScaled(value: number, significantDigits: number): string {
   if (value === 0) return "0";
   const abs = Math.abs(value);
   if (abs >= SCIENTIFIC_UPPER_BOUND || abs < SCIENTIFIC_LOWER_BOUND) {
      return scientificFormatter(significantDigits).format(value);
   }
   return scaledFormatter(significantDigits).format(value);
}

function formatUnitValue(scaled: number, significantDigits: number): string {
   const abs = Math.abs(scaled);
   if (abs >= 100) return decimalFormatter(0).format(scaled);
   if (abs >= 10) return decimalFormatter(1).format(scaled);
   if (abs >= 1) return decimalFormatter(2).format(scaled);
   return significantFormatter(significantDigits).format(scaled);
}

/**
 * Format number to specified notation
 * @param value number to format
 * @param format formatting style
 * @param significantDigits number of significant digits for compact/scaled output
 * @returns formatted string
 */
export function formatNumber(
   value: number | string | null | undefined,
   format: NumberFormat = "short",
   significantDigits = DEFAULT_SIGNIFICANT_DIGITS
): string {
   const parsed = parseNumber(value);
   if (parsed === null) return "";
   if ("text" in parsed) return parsed.text;
   const num = parsed.num;
   if (num === 0) return "0";

   if (format === "none") {
      return Math.abs(num) < SMALL_NUMBER_THRESHOLD
         ? significantFormatter(DEFAULT_SIGNIFICANT_DIGITS).format(num)
         : decimalFormatter(2).format(num);
   }

   if (
      format === "thousands" ||
      format === "millions" ||
      format === "billions"
   ) {
      const { divisor, symbol } = FORCED_UNITS[format];
      return `${formatScaled(num / divisor, significantDigits)}${symbol}`;
   }

   const abs = Math.abs(num);
   if (abs >= SCIENTIFIC_UPPER_BOUND || abs < SCIENTIFIC_LOWER_BOUND) {
      return scientificFormatter(significantDigits).format(num);
   }
   return compactFormatter(significantDigits).format(num);
}

/**
 * Format a value for tooltips and labels, keeping its precision instead of
 * compacting it (e.g. 523.06 stays 523.06, 1234567.891 becomes 1,234,567.89).
 */
export function formatValue(value: number | string | null | undefined): string {
   const parsed = parseNumber(value);
   if (parsed === null) return "";
   if ("text" in parsed) return parsed.text;
   const num = parsed.num;
   if (num === 0) return "0";
   return Math.abs(num) < SMALL_NUMBER_THRESHOLD
      ? significantFormatter(DEFAULT_SIGNIFICANT_DIGITS).format(num)
      : decimalFormatter(2).format(num);
}

export type NumberFormatter = (
   value: number | string | null | undefined
) => string;

/**
 * Create a formatter for a single axis/scale. For "short", the unit is chosen
 * from the largest absolute value in the domain so every tick shares the same
 * suffix (e.g. 0.5K, 1K, 1.5K instead of 500, 1K, 1.5K).
 */
export function createNumberFormatter(
   format: NumberFormat = "short",
   values: readonly unknown[] = []
): NumberFormatter {
   if (format !== "short") {
      return (value) => formatNumber(value, format);
   }

   const maxAbs = values.reduce<number>((max, value) => {
      const num = Number(value);
      return Number.isFinite(num) ? Math.max(max, Math.abs(num)) : max;
   }, 0);

   if (maxAbs < 1e3 || maxAbs >= SCIENTIFIC_UPPER_BOUND) {
      return (value) => formatNumber(value, "short");
   }

   const unit = SHORT_UNITS.find((candidate) => maxAbs >= candidate.value);
   if (!unit) {
      return (value) => formatNumber(value, "short");
   }

   return (value) => {
      const parsed = parseNumber(value);
      if (parsed === null) return "";
      if ("text" in parsed) return parsed.text;
      if (parsed.num === 0) return "0";
      return `${formatUnitValue(
         parsed.num / unit.value,
         DEFAULT_SIGNIFICANT_DIGITS
      )}${unit.symbol}`;
   };
}
