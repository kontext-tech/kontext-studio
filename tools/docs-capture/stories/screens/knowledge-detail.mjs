/** Screen: one curated concept in detail. */
export default {
   translations: {
      "zh-CN": {
         steps: {
            "knowledge-detail": {
               caption:
                  "概念页面会呈现 Markdown 正文，并记录其来源：生成者、验证人员、参考来源以及下次应复核的时间。"
            }
         }
      }
   },
   id: "screen:knowledge-detail",
   page: "09-ground-an-agent-in-knowledge",
   stage: "configured",
   order: 91,
   slot: 4,
   goto: "/project/local/knowledge/metrics/card-spend",
   steps: [
      {
         id: "knowledge-detail",
         caption:
            "A concept page renders the Markdown body and records where it came from: the generating actor, the people who verified it, its sources, and when it should be reviewed again.",
         before: async (page) => {
            await page.getByRole("heading", { name: "Card spend" }).waitFor();
            await page.waitForTimeout(600);
         }
      }
   ]
};
