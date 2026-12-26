const compactTokenFormatter = new Intl.NumberFormat("en-US", {
   notation: "compact",
   maximumFractionDigits: 1
});

const exactTokenFormatter = new Intl.NumberFormat("en-US");

export const formatTokenCount = (count: number): string =>
   compactTokenFormatter.format(count);

export const formatExactTokenCount = (count: number): string =>
   exactTokenFormatter.format(count);
