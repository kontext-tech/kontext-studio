import { normalizeText } from "../../lib/browser.mjs";

/**
 * Screen: project files and the detail view of a plain file.
 *
 * The fixture uploads two CSV files, a markdown note, a notebook, and a saved
 * data table, so the list is populated.
 */
export default {
   translations: {
      "zh-CN": {
         steps: {
            "file-list": {
               caption: "**文件** 列出项目中存储的所有内容。选择名称即可打开。"
            },
            "add-menu": {
               caption: "**添加** 可开始上传文件或在当前文件夹中创建笔记本。"
            },
            "upload-dialog": {
               caption: "**上传文件** 支持拖放或文件选择器，会显示允许的文件类型，并可在同名时覆盖文件。"
            },
            "file-search": {
               caption: "搜索会按名称筛选，文件类型筛选器会按格式缩小列表范围。"
            },
            "file-folder": {
               caption: "文件夹用于归组相关文件。面包屑会显示当前文件夹，选择 **根目录** 可返回项目根目录。"
            },
            "delete-confirm": {
               caption: "选择文件上的垃圾桶图标即可删除该文件。Kontext 会要求确认，因为删除文件会将其从项目中移除。"
            },
            "file-detail": {
               caption: "文件会在其详情页打开，其中记录了文件类型、大小、所有者和创建日期。"
            },
         }
      }
   },
   id: "screen:files",
   page: "04-browse-and-open-files",
   stage: "configured",
   order: 50,
   goto: "/project/local/files",
   steps: [
      {
         id: "file-list",
         caption:
            "**Files** lists everything stored in the project. Select a name to open it.",
         target: (page) => page.getByText("customers.csv", { exact: true })
      },
      {
         id: "add-menu",
         caption:
            "**Add** starts an upload or creates a notebook in the current folder.",
         before: async (page) => {
            await page.getByRole("button", { name: /^Add$/ }).click();
            await page.getByText("Upload Files", { exact: true }).waitFor();
         }
      },
      {
         id: "upload-dialog",
         caption:
            "**Upload Files** accepts drag-and-drop or a file picker, shows the allowed file types, and can overwrite a file with the same name.",
         before: async (page) => {
            await page.getByText("Upload Files", { exact: true }).click();
            await page
               .getByRole("dialog")
               .getByText("Click or drag files to this area to upload")
               .waitFor();
         }
      },
      {
         id: "file-search",
         caption:
            "Search filters by name, and the file-type filter narrows the list by format.",
         before: async (page) => {
            await page.getByRole("button", { name: "Cancel" }).click();
            const search = page.getByPlaceholder("Search files");
            await search.fill("invoice-lines");
            await search.press("Enter");
            await page.getByText("invoice-lines.csv", { exact: true }).waitFor();
         },
         afterSanitize: async (page) => {
            await normalizeText(page, ".ant-table", [
               ["less than a minute ago", "9 months ago"],
               ["a few seconds ago", "9 months ago"]
            ]);
         }
      },
      {
         id: "file-folder",
         caption:
            "Folders group related files. The breadcrumb shows the current folder, and selecting **Root** returns to the project root.",
         before: async (page) => {
            const search = page.getByPlaceholder("Search files");
            await search.fill("");
            await search.press("Enter");
            await page.getByText("reports/", { exact: true }).click();
            await page.getByText("revenue-by-month.csv", { exact: true }).waitFor();
         }
      },
      {
         id: "delete-confirm",
         caption:
            "Select the trash icon on a file to delete it. Kontext asks for confirmation because deleting a file removes it from the project.",
         before: async (page) => {
            await page.getByText("Root", { exact: true }).click();
            await page.getByText("customers.csv", { exact: true }).waitFor();
            const row = page
               .getByText("customers.csv", { exact: true })
               .locator("xpath=ancestor::tr");
            await row.getByTitle("Delete file").click();
            await page.getByText("Delete File", { exact: true }).last().waitFor();
         },
         after: async (page) => {
            await page.getByRole("button", { name: "Cancel" }).click();
         }
      },
      {
         id: "file-detail",
         caption:
            "A file opens on its details page, which records its type, size, owner, and creation date.",
         before: async (page) => {
            await page.getByText("customers.csv", { exact: true }).first().click();
            await page.waitForURL((url) => url.pathname.includes("/file/"));
            // The detail view replaces a spinner once the file loads; capture
            // the loaded state, not the loading state.
            await page.getByText("Created Date", { exact: true }).waitFor();
         }
      }
   ]
};
