import { CHAT_SESSION_ID } from "../../fixtures/chat.mjs";

/**
 * Screen: a recorded conversation.
 *
 * The transcript is replayed from the committed recording, so the answer, the
 * tool calls, and the artifact references are stable across runs.
 */
export default {
   translations: {
      "zh-CN": {
         steps: {
            "chat-detail": {
               caption:
                  "对话会保留问题、回答以及中间的步骤。工具调用以摘要行显示；展开委派调用即可查看专家的执行步骤。"
            },
            "chat-artifacts": {
               caption:
                  "产物面板会在对话旁按类型分组显示输出——笔记本、图表、数据表和图片——一次只打开一个查看器。"
            }
         }
      }
   },
   id: "screen:chat-detail",
   page: "08-chat-with-an-agent",
   stage: "configured",
   order: 81,
   slot: 2,
   collapseSidebar: true,
   goto: `/project/local/chat/${CHAT_SESSION_ID}`,
   steps: [
      {
         id: "chat-detail",
         caption:
            "A session keeps the question, the answer, and the steps in between. Tool calls appear as summary rows; expand a delegation to see the specialist's trace.",
         before: async (page) => {
            await page.getByText("Revenue by country").first().waitFor({
               timeout: 60_000
            });
            const hide = page.getByTitle("Hide artifacts");
            if (await hide.isVisible().catch(() => false)) {
               await hide.click();
            }
            await page.waitForTimeout(600);
         },
         afterSanitize: async (page) => {
            await page
               .locator(".ant-bubble-list-scroll-box")
               .evaluate((element) => {
                  element.classList.remove("ant-bubble-list-autoscroll");
                  element.scrollTop = 0;
               });
         }
      },
      {
         id: "chat-artifacts",
         caption:
            "The artifact panel groups outputs by type — notebooks, charts, data tables, and images — beside the conversation, with one viewer at a time.",
         before: async (page) => {
            await page.getByTitle("Show artifacts").click();
            await page
               .getByTestId("artifact-panel-active-title")
               .waitFor({ state: "visible" });
            await page.waitForTimeout(1200);
         }
      }
   ]
};
