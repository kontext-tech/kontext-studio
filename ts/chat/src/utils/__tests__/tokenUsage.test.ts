/// <reference types="jest" />

import {
   formatExactTokenCount,
   formatTokenCount,
   formatUsagePercent
} from "../tokenUsage";

describe("token count formatting", () => {
   it("keeps counts below one thousand exact", () => {
      expect(formatTokenCount(0)).toBe("0");
      expect(formatTokenCount(950)).toBe("950");
   });

   it("compacts thousands and millions", () => {
      expect(formatTokenCount(12_400)).toBe("12.4K");
      expect(formatTokenCount(198_500)).toBe("198.5K");
      expect(formatTokenCount(1_250_000)).toBe("1.3M");
   });

   it("formats exact counts with thousands separators", () => {
      expect(formatExactTokenCount(12400)).toBe("12,400");
   });

   it("keeps a decimal on sub-10% usage figures", () => {
      expect(formatUsagePercent(0.6915)).toBe("0.7%");
      expect(formatUsagePercent(4)).toBe("4%");
      expect(formatUsagePercent(48.24)).toBe("48%");
      expect(formatUsagePercent(0)).toBe("0%");
   });
});
