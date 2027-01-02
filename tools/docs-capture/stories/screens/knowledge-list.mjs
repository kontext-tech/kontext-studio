/**
 * Screen: the curated knowledge concept list.
 *
 * Fixtures seed three banking concepts (a metric, an entity, and a join) so the
 * list, status tags, and verification dates are populated.
 */
export default {
   translations: {
      "zh-CN": {
         steps: {
            "knowledge-list": {
               caption:
                  "**知识**保存智能体可以引用的精选概念：指标定义、实体、连接关系和标准查询。每个概念都会显示其类型、状态和信任级别；已验证的概念还会显示上次验证日期。"
            }
         }
      }
   },
   id: "screen:knowledge-list",
   page: "09-ground-an-agent-in-knowledge",
   stage: "configured",
   order: 90,
   slot: 1,
   goto: "/project/local/knowledge",
   steps: [
      {
         id: "knowledge-list",
         caption:
            "**Knowledge** holds the curated concepts an agent can cite: metric definitions, entities, joins, and golden queries. Each concept shows its type, status, and trust tier; verified concepts also show the last verification date.",
         before: async (page) => {
            await page.getByRole("heading", { name: "Knowledge" }).waitFor();
            await page.getByText("Card spend", { exact: true }).first().waitFor();
         },
         target: (page) => page.getByText("Card spend", { exact: true }).first()
      }
   ]
};
