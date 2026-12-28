/**
 * Flow: the workspace after setup.
 *
 * Runs in the configured stage, after fixtures are seeded. Captured before the
 * project-creation flow so the home page still shows a single project.
 */
export default {
   translations: {
      "zh-CN": {
         steps: {
            "landing": {
               caption: "Kontext 会打开您的工作区，并已预先创建 Local Project。"
            },
         }
      }
   },
   id: "flow:first-run-landing",
   page: "01-install-and-start",
   stage: "configured",
   flow: true,
   order: 20,
   goto: "/",
   steps: [
      {
         id: "landing",
         caption:
            "Kontext opens your workspace with the Local Project already created.",
         target: (page) => page.getByRole("heading", { name: /^Hello, / })
      }
   ]
};
