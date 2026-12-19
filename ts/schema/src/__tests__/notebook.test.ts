import { NotebookDocumentSchema } from "../notebook/document";

describe("Notebook schemas", () => {
   it("rejects non-python code block languages", () => {
      const invalidDocument = {
         title: "Notebook",
         created: 1,
         modified: 1,
         blocks: [
            {
               id: "11111111-1111-1111-1111-111111111111",
               type: "code",
               data: {
                  code: "print('hello')",
                  language: "javascript"
               }
            }
         ]
      };

      expect(() => NotebookDocumentSchema.parse(invalidDocument)).toThrow();
   });

   it("rejects header blocks that use level 1", () => {
      const invalidDocument = {
         title: "Legacy Notebook",
         created: 1,
         modified: 1,
         blocks: [
            {
               id: "11111111-1111-1111-1111-111111111111",
               type: "header",
               data: {
                  text: "Notebook Title",
                  level: 1
               }
            }
         ]
      };

      expect(() => NotebookDocumentSchema.parse(invalidDocument)).toThrow();
   });

   // A freshly inserted block has empty/placeholder data. These states are
   // persisted (a user can save with an empty block) and must round-trip,
   // otherwise reloading the notebook fails validation and empties it. See the
   // "empty notebook after save" regression.
   const parseWithBlock = (data: Record<string, unknown>, type: string) =>
      NotebookDocumentSchema.parse({
         title: "Notebook",
         created: 1,
         modified: 1,
         blocks: [
            {
               id: "11111111-1111-1111-1111-111111111111",
               type,
               data
            }
         ]
      });

   const emptyBlockCases: Array<
      [label: string, data: Record<string, unknown>, type: string]
   > = [
      ["paragraph", { text: "" }, "paragraph"],
      ["header", { text: "", level: 2 }, "header"],
      ["quote", { text: "" }, "quote"],
      ["code (python)", { code: "", language: "python" }, "code"],
      ["SQL", { title: "SQL Query", code: "" }, "sql"],
      ["mermaid", { code: "" }, "mermaid"],
      ["list", { style: "unordered", items: [], meta: {} }, "list"],
      ["table", { content: [] }, "table"],
      [
         "image without a caption",
         { file: { url: "https://example.com/a.png" } },
         "image"
      ]
   ];
   it.each(emptyBlockCases)(
      "accepts an empty %s block",
      (_label, data, type) => {
         expect(() => parseWithBlock(data, type)).not.toThrow();
      }
   );
});
