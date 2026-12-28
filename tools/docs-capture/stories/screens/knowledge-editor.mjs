/**
 * Screen: the concept editor.
 *
 * A separate story so the editor sits under the "create or edit" section of the
 * page rather than at the end of the concepts list.
 */
export default {
   translations: {
      "zh-CN": {
         steps: {
            "concept-editor": {
               caption:
                  "**新建概念**会打开编辑器，其中包含 id、类型、状态、标题、描述、标签、正文和新鲜度窗口。id 是智能体和链接使用的稳定路径。"
            }
         }
      }
   },
   id: "screen:knowledge-editor",
   page: "09-ground-an-agent-in-knowledge",
   stage: "configured",
   order: 91,
   slot: 2,
   goto: "/project/local/knowledge",
   steps: [
      {
         id: "concept-editor",
         caption:
            "**New Concept** opens the editor: id, type, status, title, description, tags, body, and the freshness window. The id is the stable path agents and links use.",
         before: async (page) => {
            await page.getByRole("button", { name: "New Concept" }).click();
            await page.getByRole("dialog").waitFor({ state: "visible" });
            await page.waitForTimeout(800);
         }
      }
   ]
};
