/// <reference types="jest" />

import { buildSeedSessionTitle } from "../sessionTitle";

describe("buildSeedSessionTitle", () => {
   it("derives the seed title from the first message", () => {
      expect(buildSeedSessionTitle("  How did\n sales   do?  ")).toBe(
         "How did sales do?"
      );
   });

   it("truncates long messages with an ellipsis", () => {
      const title = buildSeedSessionTitle("word ".repeat(30));

      expect(title.length).toBeLessThanOrEqual(60);
      expect(title.endsWith("…")).toBe(true);
   });

   it("falls back to a dated chat name for empty messages", () => {
      expect(buildSeedSessionTitle("   ")).toMatch(/^Chat - /);
   });
});
