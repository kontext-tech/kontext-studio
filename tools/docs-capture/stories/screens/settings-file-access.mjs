/** Screen: the Settings hub's File Access section. */
export default {
   translations: {
      "zh-CN": {
         steps: {
            "file-access": {
               caption:
                  "**设置 → 文件访问**会列出托管存储文件夹、您允许的文件和文件夹，以及通过环境变量添加的路径。使用**添加路径**允许某个文件或文件夹，使用**移除**撤销授权。"
            }
         }
      }
   },
   id: "screen:settings-file-access",
   page: "15-settings",
   stage: "configured",
   order: 150,
   goto: "/settings/file-access",
   steps: [
      {
         id: "file-access",
         caption:
            "**Settings → File Access** lists the managed storage folder, the files and folders you have allowed, and any paths added through the environment. Use **Add Path** to allow a file or folder, and **Remove** to revoke it.",
         before: async (page) => {
            await page
               .getByRole("heading", { name: "File Access" })
               .waitFor();
            await page.getByText("Managed storage").first().waitFor();
         },
         target: (page) => page.locator(".ant-layout-content").first()
      }
   ]
};
