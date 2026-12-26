import type { NumberFormat } from "@kontext-tech/schema";

const DEFAULT_SIGNIFICANT_DIGITS = 3;
const MAX_SIGNIFICANT_DIGITS = 10;
const PLAIN_MAX_FRACTION_DIGITS = 4;
const SMALL_NUMBER_THRESHOLD = 0.01;
// At or above this value the T unit would round to 1,000T, so use scientific.
const SCIENTIFIC_UPPER_BOUND = 999_500_000_000_000;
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
   { value: 1e6, symbol: "M" }
] as const;

const ROUND_UP_GUARD = 0.9995;

function pickShortUnit(maxAbs: number) {
   if (maxAbs < 1e6) return undefined;
   return SHORT_UNITS.find((unit) => maxAbs >= unit.value * ROUND_UP_GUARD);
}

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
            maximumSignificantDigits: significantDigits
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

function integerDigits(abs: number): number {
   if (abs < 1) return 0;
   return Math.floor(Math.log10(abs)) + 1;
}

/**
 * Pick enough significant digits to distinguish values across the domain
 * range, while keeping at least the integer digits of the largest value.
 */
function digitsForRange(min: number, max: number): number {
   const maxAbs = Math.max(Math.abs(min), Math.abs(max));
   const integer = integerDigits(maxAbs);
   const span = Math.abs(max - min);
   if (maxAbs === 0 || !(span > 0)) {
      return Math.min(
         MAX_SIGNIFICANT_DIGITS,
         Math.max(DEFAULT_SIGNIFICANT_DIGITS, integer + 2)
      );
   }
   // Assume ticks are no finer than span / 10 and keep their fraction digits.
   const fractionDigits = Math.max(0, Math.ceil(-Math.log10(span / 10)));
   return Math.min(
      MAX_SIGNIFICANT_DIGITS,
      Math.max(DEFAULT_SIGNIFICANT_DIGITS, integer + fractionDigits)
   );
}

function formatScaled(value: number, significantDigits: number): string {
   if (value === 0) return "0";
   const abs = Math.abs(value);
   if (abs >= SCIENTIFIC_UPPER_BOUND || abs < SCIENTIFIC_LOWER_BOUND) {
      return scientificFormatter(significantDigits).format(value);
   }
   return scaledFormatter(significantDigits).format(value);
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
         : decimalFormatter(PLAIN_MAX_FRACTION_DIGITS).format(num);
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

   const unit = pickShortUnit(abs);
   const unitValue = unit?.value ?? 1;
   const scaled = num / unitValue;
   const digits = Math.min(
      MAX_SIGNIFICANT_DIGITS,
      Math.max(significantDigits, integerDigits(Math.abs(scaled)) + 2)
   );
   return `${significantFormatter(digits).format(scaled)}${unit?.symbol ?? ""}`;
}

/**
 * Format a value for tooltips and labels, keeping its precision instead of
 * compacting it (e.g. 523.06 stays 523.06, 1234567.891 becomes 1,234,567.891).
 */
export function formatValue(value: number | string | null | undefined): string {
   const parsed = parseNumber(value);
   if (parsed === null) return "";
   if ("text" in parsed) return parsed.text;
   const num = parsed.num;
   if (num === 0) return "0";
   return Math.abs(num) < SMALL_NUMBER_THRESHOLD
      ? significantFormatter(DEFAULT_SIGNIFICANT_DIGITS).format(num)
      : decimalFormatter(PLAIN_MAX_FRACTION_DIGITS).format(num);
}

export type NumberFormatter = (
   value: number | string | null | undefined
) => string;

/**
 * Create a formatter for a single axis/scale. For "short", values below a
 * million are comma-grouped (1,234) and larger values pick one unit from the
 * domain so every tick shares the same suffix (e.g. 0.5M, 1M, 1.5M).
 */
export function createNumberFormatter(
   format: NumberFormat | null | undefined = "short",
   values: readonly unknown[] = []
): NumberFormatter {
   const resolvedFormat = format ?? "short";
   if (resolvedFormat !== "short") {
      return (value) => formatNumber(value, resolvedFormat);
   }

   let min = Number.POSITIVE_INFINITY;
   let max = Number.NEGATIVE_INFINITY;
   let maxAbs = 0;
   for (const value of values) {
      const num = Number(value);
      if (!Number.isFinite(num)) continue;
      if (num < min) min = num;
      if (num > max) max = num;
      const abs = Math.abs(num);
      if (abs > maxAbs) maxAbs = abs;
   }
   if (!Number.isFinite(min)) {
      min = 0;
      max = 0;
      maxAbs = 0;
   }

   if (maxAbs >= SCIENTIFIC_UPPER_BOUND) {
      return (value) => formatNumber(value, "short");
   }

   const unit = pickShortUnit(maxAbs);
   const unitValue = unit?.value ?? 1;
   const unitSymbol = unit?.symbol ?? "";
   const digits = digitsForRange(min / unitValue, max / unitValue);

   return (value) => {
      const parsed = parseNumber(value);
      if (parsed === null) return "";
      if ("text" in parsed) return parsed.text;
      if (parsed.num === 0) return "0";
      return `${significantFormatter(digits).format(
         parsed.num / unitValue
      )}${unitSymbol}`;
   };
}
