/**
 * Screen: project data sources.
 *
 * The fixtures seed and sync Chinook SQLite and the synthetic banking test dataset DuckDB.
 * The story scopes actions to the Chinook card so it stays independent of the
 * catalog connection order. The dialog is opened and captured but never
 * submitted, so the screenshot cannot create a duplicate.
 */
const chinookCard = (page) =>
   page.locator(".ant-card").filter({ hasText: "Chinook music store" }).first();
export default {
   translations: {
      "zh-CN": {
         steps: {
            "connection-list": {
               caption: "每个已连接的数据源都会显示其提供商、就绪状态、SQL 别名和连接详情。**立即同步** 会刷新其架构。"
            },
            "open-wizard": {
               caption: "选择 **新建数据源** 以添加另一个连接。"
            },
            "choose-provider": {
               caption: "选择提供商，并在同一表单中输入其连接设置。"
            },
            "edit-source": {
               caption: "**编辑** 会重新打开连接表单并填入已保存的值。将已存储的密钥留空即可保留原密钥。"
            },
            "delete-source": {
               caption: "**删除** 会在确认后移除已保存的连接及其已同步的元数据，而不会改动数据库本身。"
            },
         }
      }
   },
   id: "screen:catalogs",
   page: "03-connect-a-data-source",
   stage: "configured",
   order: 40,
   goto: "/project/local/catalogs",
   steps: [
      {
         id: "connection-list",
         caption:
            "Each connected source shows its provider, readiness, SQL alias, and connection details. **Sync Now** refreshes its schema.",
         target: (page) => page.getByText("Chinook music store", { exact: true })
      },
      {
         id: "open-wizard",
         caption: "Select **New Data Source** to add another connection.",
         target: (page) => page.getByRole("button", { name: "New Data Source" }),
         after: async (page) => {
            await page.getByRole("button", { name: "New Data Source" }).click();
            await page.getByRole("dialog").waitFor({ state: "visible" });
         }
      },
      {
         id: "choose-provider",
         caption:
            "Choose a provider and enter its connection settings in the same form.",
         target: (page) => page.getByRole("dialog").getByLabel("Provider")
      },
      {
         id: "edit-source",
         caption:
            "**Edit** reopens the connection form with its saved values. Leave a stored secret blank to keep it.",
         before: async (page) => {
            await page.getByRole("button", { name: "Cancel" }).click();
            await chinookCard(page).getByRole("button", { name: "Edit" }).click();
            await page
               .getByRole("dialog")
               .getByText("Edit Data Source")
               .waitFor();
         },
         after: async (page) => {
            await page.getByRole("button", { name: "Cancel" }).click();
         }
      },
      {
         id: "delete-source",
         caption:
            "**Delete** removes the saved connection and its synced metadata after a confirmation, without touching the database itself.",
         before: async (page) => {
            await chinookCard(page).getByRole("button", { name: "Delete" }).click();
            await page
               .getByText("Delete Chinook music store?", { exact: true })
               .last()
               .waitFor();
         },
         after: async (page) => {
            await page.getByRole("button", { name: "Cancel" }).click();
         }
      }
   ]
};
