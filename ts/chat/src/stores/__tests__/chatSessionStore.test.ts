/// <reference types="jest" />

jest.mock("../../ChatService", () => ({
   ChatService: class ChatService {}
}));

import type { ChatSessionService } from "../../types/chatSessionService";
import { createChatSessionStore } from "../chatSessionStore";

const chatSessionStore = createChatSessionStore();

describe("chatSessionStore run event flow", () => {
   beforeEach(() => {
      chatSessionStore.getState().reset();
      chatSessionStore.setState({
         projectId: "project-1",
         chatSession: {
            id: "session-1",
            projectId: "project-1",
            sessionName: "Session",
            ownerId: null,
            dateCreated: "2026-05-08T00:00:00Z",
            pythonExecutionApprovalMode: "always_ask",
            isDeleted: false
         }
      });
   });

   it("does not infer artifacts from tool_call_completed results", async () => {
      const chatService: Partial<ChatSessionService> = {
         chatStream: async (_projectId, _sessionId, _message, options) => {
            await options.onEvent?.({
               eventType: "tool_call_completed",
               eventData: {
                  tool: {
                     toolCallId: "tool-1",
                     toolName: "create_notebook",
                     result: {
                        type: "notebook_mutation",
                        success: true,
                        message: "created",
                        notebookId: "artifact-1",
                        actions: [
                           {
                              actionType: "updateMetadata",
                              sequence: 1,
                              payload: {
                                 varField: "title",
                                 value: "Notebook"
                              }
                           }
                        ]
                     }
                  }
               }
            });
            await options.onEvent?.({
               eventType: "run_completed"
            });
            options.onComplete?.();
            return {
               succeed: true,
               data: undefined
            };
         }
      };

      chatSessionStore
         .getState()
         .setChatService(chatService as ChatSessionService);

      await chatSessionStore.getState().sendMessage("hello");

      const state = chatSessionStore.getState();
      expect(state.artifacts).toHaveLength(0);
      expect(state.artifactRuntimeById).toEqual({});
   });

   it("applies artifact updates only from artifact_changed", async () => {
      const chatService: Partial<ChatSessionService> = {
         chatStream: async (_projectId, _sessionId, _message, options) => {
            await options.onEvent?.({
               eventType: "tool_call_completed",
               eventData: {
                  tool: {
                     toolCallId: "tool-1",
                     toolName: "create_notebook",
                     result: {
                        type: "notebook_mutation",
                        success: true,
                        message: "created",
                        notebookId: "artifact-1",
                        actions: [
                           {
                              actionType: "updateMetadata",
                              sequence: 1,
                              payload: {
                                 varField: "title",
                                 value: "Notebook"
                              }
                           }
                        ]
                     }
                  }
               }
            });
            await options.onEvent?.({
               eventType: "artifact_changed",
               eventData: {
                  kind: "created",
                  artifact: {
                     id: "record-1",
                     sessionId: "session-1",
                     artifactId: "artifact-1",
                     artifactType: "Notebook",
                     title: "Notebook",
                     createdAt: "2026-05-08T00:00:00Z",
                     updatedAt: "2026-05-08T00:00:00Z",
                     meta: null
                  },
                  actions: [
                     {
                        actionType: "updateMetadata",
                        sequence: 1,
                        payload: {
                           varField: "title",
                           value: "Notebook"
                        }
                     }
                  ],
                  sourceToolCallId: "tool-1"
               }
            });
            await options.onEvent?.({
               eventType: "run_completed"
            });
            options.onComplete?.();
            return {
               succeed: true,
               data: undefined
            };
         }
      };

      chatSessionStore
         .getState()
         .setChatService(chatService as ChatSessionService);

      await chatSessionStore.getState().sendMessage("hello");

      const state = chatSessionStore.getState();
      expect(state.artifacts).toHaveLength(1);
      expect(
         state.artifactRuntimeById["artifact-1"]?.pendingActions
      ).toHaveLength(1);
   });

   it("accumulates streamed usage into the session totals", async () => {
      chatSessionStore.getState().setChatSession({
         id: "session-1",
         projectId: "project-1",
         sessionName: "Session",
         ownerId: null,
         dateCreated: "2026-05-08T00:00:00Z",
         pythonExecutionApprovalMode: "always_ask",
         isDeleted: false,
         tokensInbound: 100,
         tokensOutbound: 40
      });

      const chatService: Partial<ChatSessionService> = {
         chatStream: async (_projectId, _sessionId, _message, options) => {
            await options.onEvent?.({
               eventType: "run_usage",
               eventData: {
                  usage: {
                     inputTokens: 250,
                     outputTokens: 60,
                     totalTokens: 310
                  }
               }
            });
            await options.onEvent?.({
               eventType: "run_completed",
               eventData: {
                  usage: {
                     inputTokens: 250,
                     outputTokens: 60,
                     totalTokens: 310,
                     contextTokens: 4200
                  }
               }
            });
            options.onComplete?.();
            return {
               succeed: true,
               data: undefined
            };
         }
      };

      chatSessionStore
         .getState()
         .setChatService(chatService as ChatSessionService);

      await chatSessionStore.getState().sendMessage("hello");

      const session = chatSessionStore.getState().chatSession;
      expect(session?.tokensInbound).toBe(350);
      expect(session?.tokensOutbound).toBe(100);
      expect(session?.lastTurnTokensInbound).toBe(250);
      expect(session?.lastTurnTokensOutbound).toBe(60);
      expect(session?.contextTokens).toBe(4200);
   });

   it("leaves session totals untouched when run_completed has no usage", async () => {
      const chatService: Partial<ChatSessionService> = {
         chatStream: async (_projectId, _sessionId, _message, options) => {
            await options.onEvent?.({
               eventType: "run_completed"
            });
            options.onComplete?.();
            return {
               succeed: true,
               data: undefined
            };
         }
      };

      chatSessionStore
         .getState()
         .setChatService(chatService as ChatSessionService);

      await chatSessionStore.getState().sendMessage("hello");

      const session = chatSessionStore.getState().chatSession;
      expect(session?.tokensInbound).toBeUndefined();
      expect(session?.tokensOutbound).toBeUndefined();
   });

   it("attributes member-run usage to the delegation segment, not last turn", async () => {
      chatSessionStore.getState().setChatSession({
         id: "session-1",
         projectId: "project-1",
         sessionName: "Session",
         ownerId: null,
         dateCreated: "2026-05-08T00:00:00Z",
         pythonExecutionApprovalMode: "always_ask",
         isDeleted: false,
         tokensInbound: 100,
         tokensOutbound: 40
      });

      const chatService: Partial<ChatSessionService> = {
         chatStream: async (_projectId, _sessionId, _message, options) => {
            await options.onEvent?.({
               eventType: "tool_call_started",
               eventData: {
                  tool: {
                     toolCallId: "delegation-1",
                     toolName: "delegate_task_to_member",
                     toolArgs: { member_id: "member-sql" }
                  }
               }
            });
            await options.onEvent?.({
               eventType: "tool_call_started",
               eventData: {
                  tool: {
                     toolCallId: "member-tool-1",
                     toolName: "execute_sql",
                     toolArgs: { sql: "select 1" }
                  }
               }
            });
            await options.onEvent?.({
               eventType: "run_usage",
               eventData: {
                  usage: {
                     inputTokens: 680,
                     outputTokens: 70,
                     totalTokens: 750
                  },
                  agentId: "member-sql",
                  agentName: "SQL Agent",
                  parentRunId: "coordinator-run-1"
               }
            });
            await options.onEvent?.({
               eventType: "run_completed",
               eventData: {
                  agentId: "member-sql",
                  agentName: "SQL Agent",
                  parentRunId: "coordinator-run-1",
                  usage: {
                     inputTokens: 680,
                     outputTokens: 70,
                     totalTokens: 750
                  }
               }
            });
            await options.onEvent?.({
               eventType: "tool_call_completed",
               eventData: {
                  tool: {
                     toolCallId: "delegation-1",
                     toolName: "delegate_task_to_member",
                     result: "SQL agent final answer"
                  }
               }
            });
            await options.onEvent?.({
               eventType: "run_usage",
               eventData: {
                  usage: {
                     inputTokens: 250,
                     outputTokens: 60,
                     totalTokens: 310
                  }
               }
            });
            await options.onEvent?.({
               eventType: "run_completed",
               eventData: {
                  usage: {
                     inputTokens: 250,
                     outputTokens: 60,
                     totalTokens: 310,
                     contextTokens: 4200
                  }
               }
            });
            options.onComplete?.();
            return {
               succeed: true,
               data: undefined
            };
         }
      };

      chatSessionStore
         .getState()
         .setChatService(chatService as ChatSessionService);

      await chatSessionStore.getState().sendMessage("hello");

      const state = chatSessionStore.getState();
      const assistant = state.messages[state.messages.length - 1];
      expect(assistant.status).toBe("completed");
      const delegation = assistant.segments.find(
         (segment) =>
            segment.segmentType === "tool_call" &&
            "toolCallId" in segment &&
            segment.toolCallId === "delegation-1"
      );
      expect(delegation).toMatchObject({
         toolName: "delegate_task_to_member",
         agentName: "SQL Agent",
         usage: {
            inputTokens: 680,
            outputTokens: 70,
            totalTokens: 750
         }
      });
      const memberTool = assistant.segments.find(
         (segment) =>
            segment.segmentType === "tool_call" &&
            "toolCallId" in segment &&
            segment.toolCallId === "member-tool-1"
      );
      expect(memberTool).toMatchObject({ parentId: "delegation-1" });

      const session = state.chatSession;
      expect(session?.tokensInbound).toBe(1030);
      expect(session?.tokensOutbound).toBe(170);
      expect(session?.lastTurnTokensInbound).toBe(250);
      expect(session?.lastTurnTokensOutbound).toBe(60);
      expect(session?.contextTokens).toBe(4200);
   });

   it("streams per-model-call usage live and reconciles run_completed without double counting", async () => {
      chatSessionStore.getState().setChatSession({
         id: "session-1",
         projectId: "project-1",
         sessionName: "Session",
         ownerId: null,
         dateCreated: "2026-05-08T00:00:00Z",
         pythonExecutionApprovalMode: "always_ask",
         isDeleted: false,
         tokensInbound: 100,
         tokensOutbound: 40,
         cacheReadTokens: 20,
         lastTurnCacheReadTokens: 10
      });

      const chatService: Partial<ChatSessionService> = {
         chatStream: async (_projectId, _sessionId, _message, options) => {
            await options.onEvent?.({
               eventType: "tool_call_started",
               eventData: {
                  tool: {
                     toolCallId: "delegation-1",
                     toolName: "delegate_task_to_member",
                     toolArgs: { member_id: "member-sql" }
                  }
               }
            });
            // Coordinator's first model call (routing)
            await options.onEvent?.({
               eventType: "run_usage",
               eventData: {
                  usage: {
                     inputTokens: 10,
                     outputTokens: 3,
                     totalTokens: 13,
                     cacheReadTokens: 4
                  }
               }
            });
            // Delegated member's calls
            await options.onEvent?.({
               eventType: "run_usage",
               eventData: {
                  usage: {
                     inputTokens: 10,
                     outputTokens: 2,
                     totalTokens: 12,
                     cacheReadTokens: 5
                  },
                  agentId: "member-sql",
                  agentName: "SQL Agent",
                  parentRunId: "coordinator-run-1"
               }
            });
            await options.onEvent?.({
               eventType: "run_usage",
               eventData: {
                  usage: {
                     inputTokens: 8,
                     outputTokens: 3,
                     totalTokens: 11,
                     cacheReadTokens: 2
                  },
                  agentId: "member-sql",
                  agentName: "SQL Agent",
                  parentRunId: "coordinator-run-1"
               }
            });
            // Coordinator's synthesis call
            await options.onEvent?.({
               eventType: "run_usage",
               eventData: {
                  usage: {
                     inputTokens: 20,
                     outputTokens: 5,
                     totalTokens: 25,
                     cacheReadTokens: 6
                  }
               }
            });
            await options.onEvent?.({
               eventType: "run_completed",
               eventData: {
                  agentId: "member-sql",
                  agentName: "SQL Agent",
                  parentRunId: "coordinator-run-1",
                  usage: {
                     inputTokens: 18,
                     outputTokens: 5,
                     totalTokens: 23
                  }
               }
            });
            await options.onEvent?.({
               eventType: "run_completed",
               eventData: {
                  usage: {
                     inputTokens: 30,
                     outputTokens: 8,
                     totalTokens: 38,
                     contextTokens: 4200
                  }
               }
            });
            options.onComplete?.();
            return {
               succeed: true,
               data: undefined
            };
         }
      };

      chatSessionStore
         .getState()
         .setChatService(chatService as ChatSessionService);

      await chatSessionStore.getState().sendMessage("hello");

      const state = chatSessionStore.getState();
      const assistant = state.messages[state.messages.length - 1];
      const delegation = assistant.segments.find(
         (segment) =>
            segment.segmentType === "tool_call" &&
            "toolCallId" in segment &&
            segment.toolCallId === "delegation-1"
      );
      expect(delegation).toMatchObject({
         agentName: "SQL Agent",
         usage: {
            inputTokens: 18,
            outputTokens: 5,
            totalTokens: 23
         }
      });

      const session = state.chatSession;
      expect(session?.tokensInbound).toBe(148);
      expect(session?.tokensOutbound).toBe(53);
      expect(session?.cacheReadTokens).toBe(37);
      expect(session?.lastTurnTokensInbound).toBe(30);
      expect(session?.lastTurnTokensOutbound).toBe(8);
      expect(session?.lastTurnCacheReadTokens).toBe(10);
      expect(session?.contextTokens).toBe(4200);
   });

   it("applies session_title_changed and adds title usage to session totals only", async () => {
      const seededSession = {
         id: "session-1",
         projectId: "project-1",
         sessionName: "How did sales do?",
         titleSource: "seed" as const,
         ownerId: null,
         dateCreated: "2026-05-08T00:00:00Z",
         pythonExecutionApprovalMode: "always_ask" as const,
         isDeleted: false,
         tokensInbound: 100,
         tokensOutbound: 40,
         lastTurnTokensInbound: 100,
         lastTurnTokensOutbound: 40,
         contextTokens: 500
      };
      chatSessionStore.getState().setChatSession(seededSession);
      chatSessionStore.setState({ recentSessions: [seededSession] });

      const chatService: Partial<ChatSessionService> = {
         chatStream: async (_projectId, _sessionId, _message, options) => {
            await options.onEvent?.({ eventType: "run_completed" });
            await options.onEvent?.({
               eventType: "session_title_changed",
               eventData: {
                  title: "Sales Overview",
                  usage: {
                     inputTokens: 25,
                     outputTokens: 5,
                     totalTokens: 30
                  }
               }
            });
            options.onComplete?.();
            return { succeed: true, data: undefined };
         }
      };

      chatSessionStore
         .getState()
         .setChatService(chatService as ChatSessionService);

      await chatSessionStore.getState().sendMessage("hello");

      const state = chatSessionStore.getState();
      expect(state.chatSession?.sessionName).toBe("Sales Overview");
      expect(state.chatSession?.titleSource).toBe("auto");
      expect(state.chatSession?.tokensInbound).toBe(125);
      expect(state.chatSession?.tokensOutbound).toBe(45);
      expect(state.chatSession?.lastTurnTokensInbound).toBe(100);
      expect(state.chatSession?.lastTurnTokensOutbound).toBe(40);
      expect(state.chatSession?.contextTokens).toBe(500);
      expect(state.recentSessions[0]?.sessionName).toBe("Sales Overview");
      expect(state.recentSessions[0]?.titleSource).toBe("auto");
   });
});
