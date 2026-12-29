/**
 * Screen: chat session list.
 *
 * The seeded conversation gives the list one row with its title and timestamp.
 */
export default {
   translations: {
      "zh-CN": {
         steps: {
            "chat-sessions": {
               caption:
                  "**对话**会列出项目中的所有对话。可以按名称搜索、打开对话继续聊天，或将其删除。"
            }
         }
      }
   },
   id: "screen:chat-sessions",
   page: "08-chat-with-an-agent",
   stage: "configured",
   order: 80,
   slot: 1,
   goto: "/project/local/chats",
   steps: [
      {
         id: "chat-sessions",
         caption:
            "**Chats** lists every conversation in the project. Search by name, open one to continue it, or delete it."
      }
   ]
};
