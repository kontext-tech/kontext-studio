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
                  "对话会保留问题、回答以及产生回答的工具调用。展开委派调用即可查看专家的回复。"
            },
            "chat-artifacts": {
               caption:
                  "一次运行创建的产物（图表、数据表、笔记本和图像）会在对话旁打开，因此无需离开对话即可检查结果。"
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
            "A session keeps the question, the answer, and the tool calls that produced it. Expand a delegation call to see the specialist's response.",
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
            "Artifacts the run created — charts, data tables, notebooks, and images — open beside the conversation, so you can inspect the result without leaving the chat.",
         before: async (page) => {
            await page.getByTitle("Show artifacts").click();
            await page.waitForTimeout(1200);
         }
      }
   ]
};
