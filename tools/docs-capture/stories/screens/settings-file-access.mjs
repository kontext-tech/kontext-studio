/** Screen: the Settings hub's File Access section. */
export default {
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
