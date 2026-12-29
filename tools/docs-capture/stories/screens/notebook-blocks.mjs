import { blockIds } from "../../fixtures/notebooks.mjs";

const block = (id) => (page) => page.locator(`[data-id="${id}"]`);

/**
 * Screen: notebook block types.
 *
 * `notebook-block-types.kontext` contains one example of every content block.
 */
export default {
   translations: {
      "zh-CN": {
         steps: {
            "structure": {
               caption: "笔记本是由带类型的块组成的有序列表。文本块涵盖标题、段落、列表和引用。"
            },
            "table": {
               caption: "表格块保存静态行，并可包含表头行。它们适用于无需查询的简短参考表格。"
            },
            "sql": {
               caption: "SQL 块会在文档中保存其查询、结果以及笔记本作用域内的别名。"
            },
            "python": {
               caption: "Python 块会运行代码并保留其输出。上一个块中的 SQL 别名无需重新运行查询即可使用。"
            },
            "diagram": {
               caption: "Mermaid 块会根据文本渲染图示，因此架构说明可保持可编辑。"
            },
            "image": {
               caption: "图片块会嵌入文件，并可添加说明文字和边框。"
            },
         }
      }
   },
   id: "screen:notebook-blocks",
   page: "05-work-with-notebooks",
   stage: "configured",
   collapseSidebar: true,
   order: 60,
   goto: "/project/local/files",
   steps: [
      {
         id: "structure",
         caption:
            "A notebook is an ordered list of typed blocks. Text blocks cover headings, paragraphs, lists, and quotes.",
         before: async (page) => {
            await page.getByText("notebook-block-types.kontext").first().click();
            await page.waitForURL((url) => url.pathname.includes("/notebook/"));
            await page.getByRole("heading", { name: "Block types" }).waitFor();
         },
         target: block(blockIds.featureTour.header)
      },
      {
         id: "table",
         caption:
            "Table blocks hold static rows with an optional header row. They are useful for short reference tables that do not need a query.",
         target: block(blockIds.featureTour.table)
      },
      {
         id: "sql",
         caption:
            "A SQL block keeps its query, its result, and a notebook-scoped alias in the document.",
         target: block(blockIds.featureTour.sql)
      },
      {
         id: "python",
         caption:
            "A Python block runs code and keeps its output. The SQL alias from the previous block is available without re-running the query.",
         target: block(blockIds.featureTour.code)
      },
      {
         id: "diagram",
         caption:
            "Mermaid blocks render diagrams from text, so architecture notes stay editable.",
         target: block(blockIds.featureTour.mermaid)
      },
      {
         id: "image",
         caption: "Image blocks embed a file with an optional caption and border.",
         target: block(blockIds.featureTour.image)
      }
   ]
};
