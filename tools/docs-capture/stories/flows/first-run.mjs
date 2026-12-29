/**
 * Flow: first run (before setup).
 *
 * `kontext serve` seeds a placeholder local profile, so the app usually
 * opens directly on the home page. `/setup` is the optional way to replace that
 * placeholder before adding data.
 *
 * Runs before `POST /setup` (stage `unconfigured`).
 */
export default {
   translations: {
      "zh-CN": {
         steps: {
            "setup-page": {
               caption: "首次启动时，Kontext 会打开设置页面以创建您的本地个人资料。"
            },
            "profile": {
               caption: "输入名、可选的姓以及电子邮箱地址。"
            },
            "finish": {
               caption: "选择 **创建本地个人资料**。Kontext 会将个人资料保存在这台机器上，并为您登录。"
            },
         }
      }
   },
   id: "flow:first-run",
   page: "01-install-and-start",
   stage: "unconfigured",
   flow: true,
   order: 10,
   goto: "/setup",
   steps: [
      {
         id: "setup-page",
         caption:
            "On first launch, Kontext opens the setup page to create your local profile.",
         target: (page) =>
            page.getByRole("heading", { name: "Set up Kontext Studio" })
      },
      {
         id: "profile",
         caption: "Enter a first name, an optional last name, and an email address.",
         before: async (page) => {
            await page.getByLabel("First name").fill("Raymond");
            await page.getByLabel("Last name").fill("Tang");
            await page.getByLabel("Email").fill("raymond.tang@example.com");
         },
         target: (page) => page.getByLabel("First name")
      },
      {
         id: "finish",
         caption:
            "Select **Create local profile**. Kontext stores the profile on this machine and signs you in.",
         target: (page) =>
            page.getByRole("button", { name: "Create local profile" })
      }
   ]
};
