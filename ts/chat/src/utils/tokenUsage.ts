import { formatNumberWithCommas } from "@kontext-tech/common";

const compactTokenFormatter = new Intl.NumberFormat("en-US", {
   notation: "compact",
   maximumFractionDigits: 1
});

export const formatTokenCount = (count: number): string =>
   compactTokenFormatter.format(count);

export const formatExactTokenCount = (count: number): string =>
   formatNumberWithCommas(count);

export const formatTokenPair = (inbound: number, outbound: number): string =>
   `${formatTokenCount(inbound)} in · ${formatTokenCount(outbound)} out`;

export const formatExactTokenPair = (
   inbound: number,
   outbound: number
): string =>
   `${formatExactTokenCount(inbound)} in · ${formatExactTokenCount(outbound)} out`;

export const formatUsagePercent = (value: number): string => {
   if (!Number.isFinite(value) || value <= 0) {
      return "0%";
   }
   if (value < 10) {
      const rounded = Math.round(value * 10) / 10;
      return rounded % 1 === 0 ? `${rounded}%` : `${rounded.toFixed(1)}%`;
   }
   return `${Math.round(value)}%`;
};
