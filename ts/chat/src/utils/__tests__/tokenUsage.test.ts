/// <reference types="jest" />

import { formatExactTokenCount, formatTokenCount } from "../tokenUsage";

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
});
