/// <reference types="jest" />

jest.mock("../../ChatService", () => ({
   ChatService: class ChatService {}
}));

import type { ChatSessionUsage } from "@kontext-tech/schema";
import type { ChatSessionServiceContract } from "../../types/chatSessionService";
import { createChatSessionStore } from "../chatSessionStore";

const chatSessionStore = createChatSessionStore();

const usageSnapshot = (
   overrides: Partial<ChatSessionUsage>
): ChatSessionUsage => ({
   tokensInbound: 0,
   tokensOutbound: 0,
   cacheReadTokens: 0,
   lastTurnTokensInbound: null,
   lastTurnTokensOutbound: null,
   lastTurnCacheReadTokens: null,
   contextTokens: null,
   ...overrides
});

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
      const chatService: Partial<ChatSessionServiceContract> = {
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
         .setChatService(chatService as ChatSessionServiceContract);

      await chatSessionStore.getState().sendMessage("hello");

      const state = chatSessionStore.getState();
      expect(state.artifacts).toHaveLength(0);
      expect(state.artifactRuntimeById).toEqual({});
   });

   it("applies artifact updates only from artifact_changed", async () => {
      const chatService: Partial<ChatSessionServiceContract> = {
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
         .setChatService(chatService as ChatSessionServiceContract);

      await chatSessionStore.getState().sendMessage("hello");

      const state = chatSessionStore.getState();
      expect(state.artifacts).toHaveLength(1);
      expect(
         state.artifactRuntimeById["artifact-1"]?.pendingActions
      ).toHaveLength(1);
   });

   it("applies authoritative backend session usage snapshots", async () => {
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

      const chatService: Partial<ChatSessionServiceContract> = {
         chatStream: async (_projectId, _sessionId, _message, options) => {
            await options.onEvent?.({
               eventType: "run_usage",
               eventData: {
                  usage: {
                     inputTokens: 250,
                     outputTokens: 60,
                     totalTokens: 310
                  },
                  sessionUsage: usageSnapshot({
                     tokensInbound: 350,
                     tokensOutbound: 100,
                     lastTurnTokensInbound: 250,
                     lastTurnTokensOutbound: 60,
                     contextTokens: 310
                  })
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
                  },
                  sessionUsage: usageSnapshot({
                     tokensInbound: 350,
                     tokensOutbound: 100,
                     lastTurnTokensInbound: 250,
                     lastTurnTokensOutbound: 60,
                     contextTokens: 4200
                  })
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
         .setChatService(chatService as ChatSessionServiceContract);

      await chatSessionStore.getState().sendMessage("hello");

      const session = chatSessionStore.getState().chatSession;
      expect(session?.tokensInbound).toBe(350);
      expect(session?.tokensOutbound).toBe(100);
      expect(session?.lastTurnTokensInbound).toBe(250);
      expect(session?.lastTurnTokensOutbound).toBe(60);
      expect(session?.contextTokens).toBe(4200);
   });

   it("leaves session totals untouched when run_completed has no usage", async () => {
      const chatService: Partial<ChatSessionServiceContract> = {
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
         .setChatService(chatService as ChatSessionServiceContract);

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

      const chatService: Partial<ChatSessionServiceContract> = {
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
                  sessionUsage: usageSnapshot({
                     tokensInbound: 780,
                     tokensOutbound: 110
                  }),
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
                  },
                  sessionUsage: usageSnapshot({
                     tokensInbound: 780,
                     tokensOutbound: 110
                  })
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
                  },
                  sessionUsage: usageSnapshot({
                     tokensInbound: 1030,
                     tokensOutbound: 170,
                     lastTurnTokensInbound: 250,
                     lastTurnTokensOutbound: 60,
                     contextTokens: 310
                  })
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
                  },
                  sessionUsage: usageSnapshot({
                     tokensInbound: 1030,
                     tokensOutbound: 170,
                     lastTurnTokensInbound: 250,
                     lastTurnTokensOutbound: 60,
                     lastTurnCacheReadTokens: 0,
                     contextTokens: 4200
                  })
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
         .setChatService(chatService as ChatSessionServiceContract);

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

      const chatService: Partial<ChatSessionServiceContract> = {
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
                  },
                  sessionUsage: usageSnapshot({
                     tokensInbound: 110,
                     tokensOutbound: 43,
                     cacheReadTokens: 24,
                     lastTurnTokensInbound: 10,
                     lastTurnTokensOutbound: 3,
                     lastTurnCacheReadTokens: 4,
                     contextTokens: 13
                  })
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
                  sessionUsage: usageSnapshot({
                     tokensInbound: 120,
                     tokensOutbound: 45,
                     cacheReadTokens: 29,
                     lastTurnTokensInbound: 10,
                     lastTurnTokensOutbound: 3,
                     lastTurnCacheReadTokens: 4,
                     contextTokens: 13
                  }),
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
                  sessionUsage: usageSnapshot({
                     tokensInbound: 128,
                     tokensOutbound: 48,
                     cacheReadTokens: 31,
                     lastTurnTokensInbound: 10,
                     lastTurnTokensOutbound: 3,
                     lastTurnCacheReadTokens: 4,
                     contextTokens: 13
                  }),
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
                  },
                  sessionUsage: usageSnapshot({
                     tokensInbound: 148,
                     tokensOutbound: 53,
                     cacheReadTokens: 37,
                     lastTurnTokensInbound: 30,
                     lastTurnTokensOutbound: 8,
                     lastTurnCacheReadTokens: 10,
                     contextTokens: 25
                  })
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
                  },
                  sessionUsage: usageSnapshot({
                     tokensInbound: 148,
                     tokensOutbound: 53,
                     cacheReadTokens: 37,
                     lastTurnTokensInbound: 30,
                     lastTurnTokensOutbound: 8,
                     lastTurnCacheReadTokens: 10,
                     contextTokens: 25
                  })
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
                  },
                  sessionUsage: usageSnapshot({
                     tokensInbound: 148,
                     tokensOutbound: 53,
                     cacheReadTokens: 37,
                     lastTurnTokensInbound: 30,
                     lastTurnTokensOutbound: 8,
                     lastTurnCacheReadTokens: 10,
                     contextTokens: 4200
                  })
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
         .setChatService(chatService as ChatSessionServiceContract);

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

   it("applies session_title_changed with backend usage snapshot", async () => {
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

      const chatService: Partial<ChatSessionServiceContract> = {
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
                  },
                  sessionUsage: usageSnapshot({
                     tokensInbound: 125,
                     tokensOutbound: 45,
                     lastTurnTokensInbound: 100,
                     lastTurnTokensOutbound: 40,
                     contextTokens: 500
                  })
               }
            });
            options.onComplete?.();
            return { succeed: true, data: undefined };
         }
      };

      chatSessionStore
         .getState()
         .setChatService(chatService as ChatSessionServiceContract);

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

describe("chatSessionStore tool call durations", () => {
   it("records the client-measured duration when a tool call completes", async () => {
      const store = createChatSessionStore();
      store.setState({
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

      const chatService: Partial<ChatSessionServiceContract> = {
         chatStream: async (_projectId, _sessionId, _message, options) => {
            await options.onEvent?.({
               eventType: "tool_call_started",
               eventData: {
                  tool: {
                     toolCallId: "tool-1",
                     toolName: "execute_sql",
                     toolArgs: {}
                  }
               }
            });
            await options.onEvent?.({
               eventType: "tool_call_completed",
               eventData: {
                  tool: {
                     toolCallId: "tool-1",
                     toolName: "execute_sql",
                     result: {
                        type: "sql_validation",
                        success: true,
                        message: "ok"
                     }
                  }
               }
            });
            await options.onEvent?.({ eventType: "run_completed" });
            options.onComplete?.();
            return { succeed: true, data: undefined };
         }
      };

      store
         .getState()
         .setChatService(chatService as ChatSessionServiceContract);
      await store.getState().sendMessage("hello");

      const duration = store.getState().toolCallDurations["tool-1"];
      expect(typeof duration).toBe("number");
      expect(duration).toBeGreaterThanOrEqual(0);
   });
});

describe("chatSessionStore inline Python approval", () => {
   const assistantMessageWithToolCall = (
      toolCallId: string,
      toolName = "execute_python_code"
   ) =>
      [
         {
            id: "ai-1",
            type: "assistant",
            status: "streaming",
            segments: [
               {
                  segmentType: "tool_call",
                  cid: "seg-1",
                  parentId: null,
                  toolCallId,
                  toolName,
                  toolArgs: { code: "print(1)" },
                  status: "started"
               }
            ]
         }
      ] as unknown as import("@kontext-tech/schema").ChatMessage[];

   it("attaches the request to the matching segment and resolves the decision", async () => {
      const store = createChatSessionStore();
      store.setState({
         messages: assistantMessageWithToolCall("call-1")
      });

      const decision = store.getState().requestPythonExecutionApproval({
         toolCallId: "call-1",
         toolName: "execute_python_code",
         targetType: "notebook",
         code: "print(1)",
         notebookId: "nb-1",
         blockId: "block-1"
      });

      expect(store.getState().pendingPythonApproval?.segmentToolCallId).toBe(
         "call-1"
      );
      expect(store.getState().pendingPythonApproval?.request.code).toBe(
         "print(1)"
      );

      store.getState().resolvePythonExecutionApproval({
         approved: true,
         autoApproveFutureRuns: true
      });

      await expect(decision).resolves.toEqual({
         approved: true,
         autoApproveFutureRuns: true
      });
      expect(store.getState().pendingPythonApproval).toBeNull();
   });

   it("cancels a pending approval when messages are cleared", async () => {
      const store = createChatSessionStore();
      const decision = store.getState().requestPythonExecutionApproval({
         toolName: "execute_python_code",
         targetType: "session",
         code: "print(1)"
      });

      expect(store.getState().pendingPythonApproval).not.toBeNull();
      store.getState().clearMessages();

      await expect(decision).resolves.toEqual({ approved: false });
      expect(store.getState().pendingPythonApproval).toBeNull();
   });

   it("falls back to the newest started external tool call when the request omits the id", async () => {
      const store = createChatSessionStore();
      store.setState({
         messages: assistantMessageWithToolCall("synthetic-1")
      });

      const decision = store.getState().requestPythonExecutionApproval({
         toolName: "execute_python_code",
         targetType: "session",
         code: "print(1)"
      });

      expect(store.getState().pendingPythonApproval?.segmentToolCallId).toBe(
         "synthetic-1"
      );

      store.getState().resolvePythonExecutionApproval({ approved: false });
      await expect(decision).resolves.toEqual({ approved: false });
   });
});

describe("chatSessionStore error cleanup", () => {
   const makeStore = () => {
      const store = createChatSessionStore();
      store.setState({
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
      return store;
   };

   it("closes started tool calls and clears loading on run_error", async () => {
      const store = makeStore();
      const chatService: Partial<ChatSessionServiceContract> = {
         chatStream: async (_projectId, _sessionId, _message, options) => {
            await options.onEvent?.({
               eventType: "tool_call_started",
               eventData: {
                  tool: {
                     toolCallId: "delegation-1",
                     toolName: "delegate_task_to_member",
                     toolArgs: { member_id: "notebook" }
                  }
               }
            });
            await options.onEvent?.({
               eventType: "tool_call_started",
               eventData: {
                  tool: {
                     toolCallId: "nested-1",
                     toolName: "create_notebook",
                     toolArgs: { title: "Pipeline" }
                  }
               }
            });
            await options.onEvent?.({
               eventType: "run_error",
               errorDetails: "Engine protocol error"
            });
            options.onComplete?.();
            return { succeed: true, data: undefined };
         }
      };
      store
         .getState()
         .setChatService(chatService as ChatSessionServiceContract);

      await store.getState().sendMessage("hello");

      const state = store.getState();
      expect(state.isLoading).toBe(false);
      const assistant = state.messages.find(
         (message) => message.type === "assistant"
      );
      expect(assistant?.status).toBe("error");
      const toolSegments = (assistant?.segments ?? []).filter(
         (segment) => segment.segmentType === "tool_call"
      );
      expect(toolSegments).toHaveLength(2);
      expect(
         toolSegments.every(
            (segment) =>
               "status" in segment &&
               segment.status === "error" &&
               "toolCallError" in segment &&
               segment.toolCallError === "Engine protocol error"
         )
      ).toBe(true);
      expect(
         assistant?.segments.some((segment) => segment.segmentType === "error")
      ).toBe(true);
   });

   it("closes started tool calls when the stream fails", async () => {
      const store = makeStore();
      const chatService: Partial<ChatSessionServiceContract> = {
         chatStream: async (_projectId, _sessionId, _message, options) => {
            await options.onEvent?.({
               eventType: "tool_call_started",
               eventData: {
                  tool: {
                     toolCallId: "tool-1",
                     toolName: "delegate_task_to_member",
                     toolArgs: {}
                  }
               }
            });
            options.onError?.(new Error("stream failed"));
            return { succeed: true, data: undefined };
         }
      };
      store
         .getState()
         .setChatService(chatService as ChatSessionServiceContract);

      await store.getState().sendMessage("hello");

      const state = store.getState();
      expect(state.isLoading).toBe(false);
      const assistant = state.messages.find(
         (message) => message.type === "assistant"
      );
      expect(assistant?.status).toBe("error");
      const toolSegment = assistant?.segments.find(
         (segment) => segment.segmentType === "tool_call"
      );
      expect(toolSegment).toMatchObject({
         status: "error",
         toolCallError: "stream failed"
      });
   });
});
