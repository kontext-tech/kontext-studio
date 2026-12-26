const compactTokenFormatter = new Intl.NumberFormat("en-US", {
   notation: "compact",
   maximumFractionDigits: 1
});

const exactTokenFormatter = new Intl.NumberFormat("en-US");

export const formatTokenCount = (count: number): string =>
   compactTokenFormatter.format(count);

export const formatExactTokenCount = (count: number): string =>
   exactTokenFormatter.format(count);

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
