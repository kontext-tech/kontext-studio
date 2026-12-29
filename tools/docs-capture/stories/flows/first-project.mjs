/**
 * Flow: open the workspace and create a project.
 *
 * Runs after `POST /setup`. Covers the home dashboard and creating a project.
 */
export default {
   translations: {
      "zh-CN": {
         steps: {
            "open-create": {
               caption: "在首页选择 **创建项目**。"
            },
            "name-project": {
               caption: "为项目命名。Kontext 会根据名称生成项目代码，该代码会出现在项目 URL 中。"
            },
            "confirm": {
               caption: "在对话框中选择 **创建项目** 以打开新项目。"
            },
         }
      }
   },
   id: "flow:first-project",
   page: "02-create-a-project",
   stage: "configured",
   flow: true,
   order: 30,
   goto: "/",
   steps: [
      {
         id: "open-create",
         caption: "Select **Create Project** on the home page.",
         target: (page) => page.getByRole("button", { name: "Create Project" }),
         after: async (page) => {
            await page.getByRole("button", { name: "Create Project" }).first().click();
            await page
               .getByRole("dialog")
               .getByLabel("Project Name")
               .waitFor({ state: "visible" });
         }
      },
      {
         id: "name-project",
         caption:
            "Give the project a name. Kontext derives the project code from it, and the code appears in the project URL.",
         before: async (page) => {
            await page.getByRole("dialog").getByLabel("Project Name").fill("Sales Analysis");
         },
         target: (page) => page.getByRole("dialog").getByLabel("Project Name")
      },
      {
         id: "confirm",
         caption: "Select **Create Project** in the dialog to open the new project.",
         target: (page) =>
            page.getByRole("dialog").getByRole("button", { name: "Create Project" }),
         after: async (page) => {
            await page
               .getByRole("dialog")
               .getByRole("button", { name: "Create Project" })
               .click();
            await page
               .getByText("Sales Analysis", { exact: false })
               .first()
               .waitFor({ state: "visible" });
         }
      }
   ]
};
