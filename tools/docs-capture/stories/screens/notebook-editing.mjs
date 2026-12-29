import { blockIds } from "../../fixtures/notebooks.mjs";

const popover = (page) => page.locator(".ce-popover--opened").last();

const firstBlock = (page) =>
   page.locator(`[data-id="${blockIds.featureTour.header}"]`);

/**
 * Screen: inserting, arranging, and previewing notebook blocks.
 *
 * The plus and settings buttons belong to the Editor.js block toolbar and are
 * only visible on hover, so the story activates a block first.
 */
export default {
   translations: {
      "zh-CN": {
         steps: {
            "insert-menu": {
               caption: "将鼠标悬停在块上并选择 **+** 可插入另一个块，例如文本、表格、SQL、Python 代码、图表、图示或图片。"
            },
            "block-actions": {
               caption: "块设置菜单可更改块类型和标题级别，并在笔记本中移动块。"
            },
            "preview-mode": {
               caption: "选择眼睛图标可在隐藏编辑控件的情况下预览笔记本；选择铅笔图标可返回编辑。"
            },
         }
      }
   },
   id: "screen:notebook-editing",
   page: "05-work-with-notebooks",
   stage: "configured",
   slot: 5,
   order: 65,
   collapseSidebar: true,
   goto: "/project/local/files",
   steps: [
      {
         id: "insert-menu",
         caption:
            "Hover a block and select **+** to insert another block, such as text, a table, SQL, Python code, a chart, a diagram, or an image.",
         before: async (page) => {
            await page.getByText("notebook-block-types.kontext").first().click();
            await page.waitForURL((url) => url.pathname.includes("/notebook/"));
            await page.getByRole("heading", { name: "Block types" }).waitFor();
            await firstBlock(page).hover();
            await page.locator(".ce-toolbar__plus").click();
            await page.waitForTimeout(600);
         }
      },
      {
         id: "block-actions",
         caption:
            "The block settings menu changes the block type and heading level, and moves it within the notebook.",
         before: async (page) => {
            await page.keyboard.press("Escape");
            await firstBlock(page).hover();
            await page.locator(".ce-toolbar__settings-btn").click();
            await page.waitForTimeout(600);
         }
      },
      {
         id: "preview-mode",
         caption:
            "Select the eye icon to preview the notebook without editing controls; select the pencil to return to editing.",
         before: async (page) => {
            await page.keyboard.press("Escape");
            const header = page
               .locator(".kontext-notebook-editor > div")
               .first();
            await header
               .getByRole("button")
               .filter({ hasNotText: "Save" })
               .first()
               .click();
            await page.waitForTimeout(800);
         }
      }
   ]
};
