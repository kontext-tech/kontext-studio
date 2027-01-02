import path from "node:path";

import { repoRoot } from "../../lib/paths.mjs";

/**
 * Screen: starting a new chat and staging an attachment.
 *
 * The composer is the `PROJECT` route, which has no other screenshot. Staging
 * a file shows the attachment tray without sending a message.
 */
export default {
   translations: {
      "zh-CN": {
         steps: {
            "new-chat": {
               caption:
                  "**新建对话**会打开一个空对话。在发送第一条消息前，可在输入框中选择模型和 Python 执行审批模式；每个对话都可以查询项目的所有数据源。"
            },
            "chat-attachment": {
               caption:
                  "**附加文件**会为该对话暂存一个数据文件，让智能体可以同时查询该文件和项目数据。"
            }
         }
      }
   },
   id: "screen:chat-new",
   page: "08-chat-with-an-agent",
   stage: "configured",
   slot: 3,
   order: 79,
   collapseSidebar: true,
   goto: "/project/local",
   steps: [
      {
         id: "new-chat",
         caption:
            "**New Chat** opens an empty conversation. The composer chooses the model and the Python approval mode before the first message; every chat can query all project data sources.",
         before: async (page) => {
            await page.getByText("Ask your data", { exact: true }).waitFor();
            await page.waitForTimeout(800);
         }
      },
      {
         id: "chat-attachment",
         caption:
            "**Attach files** stages a data file for the conversation so the agent can query it alongside the project data.",
         before: async (page) => {
            await page.locator('input[type="file"]').setInputFiles(
               path.join(
                  repoRoot,
                  "tools",
                  "docs-capture",
                  "fixtures",
                  "attachment-query.csv"
               )
            );
            await page.getByText("attachment-query.csv").first().waitFor({
               timeout: 60_000
            });
            await page.waitForTimeout(800);
         }
      }
   ]
};
