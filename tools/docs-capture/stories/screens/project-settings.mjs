/** Screen: the project settings modal. */
export default {
   translations: {
      "zh-CN": {
         steps: {
            "project-settings": {
               caption:
                  "**项目设置**可从项目卡片或项目切换器打开，用于编辑项目名称和描述。"
            }
         }
      }
   },
   id: "screen:project-settings",
   page: "13-project-settings",
   stage: "configured",
   order: 130,
   slot: 1,
   goto: "/",
   steps: [
      {
         id: "project-settings",
         caption:
            "**Project Settings** opens from a project card or the project switcher and edits the project name and description.",
         before: async (page) => {
            await page
               .getByRole("button", { name: /^Settings for / })
               .first()
               .waitFor({ timeout: 60_000 });
            await page
               .getByRole("button", { name: /^Settings for / })
               .first()
               .click();
            await page.getByRole("dialog").waitFor({ state: "visible" });
            await page.waitForTimeout(600);
         },
         screenshotTarget: (page) => page.locator(".ant-modal").first()
      }
   ]
};
