/** Screen: the desktop app workspace. */
export default {
   translations: {
      "zh-CN": {
         steps: {
            "desktop": {
               caption:
                  "桌面应用会打开与本地服务器相同的工作区、项目和设置。"
            }
         }
      }
   },
   id: "screen:desktop-app",
   page: "16-desktop-app",
   stage: "configured",
   order: 25,
   slot: 1,
   goto: "/",
   steps: [
      {
         id: "desktop",
         caption:
            "The desktop app opens the same workspace, projects, and settings as the local server.",
         before: async (page) => {
            await page.getByRole("heading", { name: /^Hello, / }).waitFor({
               timeout: 60_000
            });
         }
      }
   ]
};
