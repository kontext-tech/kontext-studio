import {
   createNumberFormatter,
   formatNumber,
   formatValue
} from "../formatUtils";

describe("formatNumber", () => {
   it("formats numbers correctly", () => {
      expect(formatNumber(0, "short")).toBe("0");
      expect(formatNumber(100, "short")).toBe("100");
      expect(formatNumber(999, "short")).toBe("999");
      expect(formatNumber(1000, "short")).toBe("1K");
      expect(formatNumber(1500, "short")).toBe("1.5K");
      expect(formatNumber(1000000, "short")).toBe("1M");
      expect(formatNumber(1500000, "short")).toBe("1.5M");
      expect(formatNumber(1000000000, "short")).toBe("1B");
      expect(formatNumber(1500000000, "short")).toBe("1.5B");
      expect(formatNumber(1000000000000, "short")).toBe("1T");
   });

   it("handles negative numbers", () => {
      expect(formatNumber(-1000, "short")).toBe("-1K");
      expect(formatNumber(-1500000, "short")).toBe("-1.5M");
   });

   it("handles custom significant digits", () => {
      expect(formatNumber(1500, "short", 2)).toBe("1.5K");
      expect(formatNumber(1234, "short", 3)).toBe("1.23K");
   });

   it("handles string inputs", () => {
      expect(formatNumber("1000", "short")).toBe("1K");
      expect(formatNumber("abc")).toBe("abc");
   });

   it("defaults to short", () => {
      expect(formatNumber(1000)).toBe("1K");
      expect(formatNumber(1500)).toBe("1.5K");
      expect(formatNumber(1000000)).toBe("1M");
   });

   it("handles explicit formats", () => {
      expect(formatNumber(1234, "thousands")).toBe("1.23K");
      expect(formatNumber(1234567, "millions")).toBe("1.23M");
      expect(formatNumber(1234567890, "billions")).toBe("1.23B");
      expect(formatNumber(1234, "none")).toBe("1,234");
   });

   it("keeps precision for small numbers", () => {
      expect(formatNumber(0.04, "short")).toBe("0.04");
      expect(formatNumber(-0.04, "short")).toBe("-0.04");
      expect(formatNumber(0.25, "short")).toBe("0.25");
      expect(formatNumber(0.00001, "none")).toBe("0.00001");
   });

   it("rounds across unit boundaries", () => {
      expect(formatNumber(999950, "short")).toBe("1M");
      expect(formatNumber(999999999, "short")).toBe("1B");
   });

   it("handles zero and small values with forced units", () => {
      expect(formatNumber(0, "thousands")).toBe("0");
      expect(formatNumber(42, "thousands")).toBe("0.042K");
      expect(formatNumber(400, "millions")).toBe("0.0004M");
      expect(formatNumber(1000000, "thousands")).toBe("1,000K");
      expect(formatNumber(1234567, "thousands")).toBe("1,230K");
   });

   it("handles non-finite and empty inputs", () => {
      expect(formatNumber(null)).toBe("");
      expect(formatNumber(undefined)).toBe("");
      expect(formatNumber("")).toBe("");
      expect(formatNumber(Number.POSITIVE_INFINITY)).toBe("Infinity");
      expect(formatNumber(1e15)).toBe("1E15");
   });
});

describe("formatValue", () => {
   it("keeps precision for tooltips and labels", () => {
      expect(formatValue(523.06)).toBe("523.06");
      expect(formatValue(195.1)).toBe("195.1");
      expect(formatValue(1234567.891)).toBe("1,234,567.89");
      expect(formatValue(0.00123)).toBe("0.00123");
      expect(formatValue(0)).toBe("0");
   });

   it("handles string and empty inputs", () => {
      expect(formatValue("abc")).toBe("abc");
      expect(formatValue(null)).toBe("");
      expect(formatValue("")).toBe("");
   });
});

describe("createNumberFormatter", () => {
   it("uses one unit for all values in a domain", () => {
      const formatter = createNumberFormatter("short", [900, 1200]);
      expect(formatter(900)).toBe("0.9K");
      expect(formatter(1200)).toBe("1.2K");
      expect(formatter(0)).toBe("0");
   });

   it("trims decimals per magnitude within the unit", () => {
      const formatter = createNumberFormatter("short", [0, 1500]);
      expect(formatter(500)).toBe("0.5K");
      expect(formatter(1000)).toBe("1K");
      expect(formatter(1500)).toBe("1.5K");
   });

   it("leaves small domains unscaled", () => {
      const formatter = createNumberFormatter("short", [0, 523.06]);
      expect(formatter(523.06)).toBe("523");
   });

   it("honors explicit formats", () => {
      expect(createNumberFormatter("none", [1234])(1234)).toBe("1,234");
      expect(createNumberFormatter("thousands", [1500])(1500)).toBe("1.5K");
   });
});
