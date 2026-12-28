import { blockIds } from "../../fixtures/notebooks.mjs";

/**
 * Screen: the SQL block's full editor drawer.
 *
 * The inline block shows the query summary and result; the code icon opens the
 * full editor with the SQL and run controls.
 */
export default {
   translations: {
      "zh-CN": {
         steps: {
            "sql-drawer": {
               caption: "在 SQL 块上选择 **在完整编辑器中打开** 可将其展开。它会显示查询、**执行** 操作，以及包含结果网格和列类型的 **输出** 标签页。"
            },
         }
      }
   },
   id: "screen:sql-drawer",
   page: "05-work-with-notebooks",
   stage: "configured",
   slot: 2,
   order: 62,
   collapseSidebar: true,
   goto: "/project/local/files",
   steps: [
      {
         id: "sql-drawer",
         caption:
            "Select **Open in full editor** on a SQL block to expand it. It shows the query, the **Execute** action, and an **Output** tab with the result grid and column types.",
         before: async (page) => {
            await page.getByText("notebook-block-types.kontext").first().click();
            await page.waitForURL((url) => url.pathname.includes("/notebook/"));
            await page.getByRole("heading", { name: "Block types" }).waitFor();
            const block = page.locator(`[data-id="${blockIds.featureTour.sql}"]`);
            await block.scrollIntoViewIfNeeded();
            await block.getByRole("button", { name: "Open in full editor" }).click();
            await page.locator(".ant-drawer").waitFor({ state: "visible" });
            await page.waitForTimeout(600);
         }
      }
   ]
};
