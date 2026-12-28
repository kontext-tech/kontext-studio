import { CHAT_SESSION_ID } from "../../fixtures/chat.mjs";

/**
 * Clip: the README demo.
 *
 * Opens the seeded conversation, then the notebook artifact it produced, and
 * scrolls through the SQL block, chart, and Python block. The README embeds
 * the GIF directly.
 */
export default {
   id: "media:chat-notebook-demo",
   kind: "media",
   page: "08-chat-with-an-agent",
   stage: "configured",
   destination: "readme",
   order: 89,
   formats: ["gif"],
   goto: `/project/local/chat/${CHAT_SESSION_ID}`,
   collapseSidebar: true,
   viewport: { width: 1280, height: 960 },
   width: 960,
   fps: 12,
   trimToReady: true,
   ready: async (page) => {
      await page.getByText("Revenue by country").first().waitFor({
         timeout: 60_000
      });
   },
   steps: [
      {
         id: "answer",
         pause: 1600,
         before: async (page, { click }) => {
            const hide = page.getByTitle("Hide artifacts");
            await hide.waitFor({ state: "visible", timeout: 8_000 }).catch(() => {});
            if (await hide.isVisible().catch(() => false)) {
               await click(hide);
            }
            await page
               .locator(".ant-bubble-list-scroll-box")
               .evaluate((element) => {
                  element.classList.remove("ant-bubble-list-autoscroll");
                  element.scrollTop = 0;
               });
         }
      },
      {
         id: "open-notebook",
         pause: 1800,
         before: async (page, { click, pause }) => {
            await click(page.getByTitle("Show artifacts"));
            const tab = page.getByRole("tab", {
               name: "Revenue by country notebook",
               exact: true
            });
            await tab.waitFor({ state: "visible" });
            await click(tab);
            await pause(1600);
         }
      },
      {
         id: "scroll-chart",
         pause: 1700,
         before: async (page, { pause }) => {
            const content = page
               .locator(".ant-layout-content")
               .filter({ has: page.locator("#editorjs-container") })
               .last();
            await content.evaluate((element) => {
               element.scrollTo({ top: 420, behavior: "smooth" });
            });
            await pause(1400);
         }
      },
      {
         id: "scroll-python",
         pause: 1700,
         before: async (page, { pause }) => {
            const content = page
               .locator(".ant-layout-content")
               .filter({ has: page.locator("#editorjs-container") })
               .last();
            await content.evaluate((element) => {
               element.scrollTo({ top: 980, behavior: "smooth" });
            });
            await pause(1600);
         }
      }
   ]
};
