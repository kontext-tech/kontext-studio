import { isDelegationTool } from "../utils/toolNameUtils";
import { translate } from "@kontext-tech/i18n";
import { RunEvent } from "@kontext-tech/schema";
import type {
   ArtifactChangedEventData,
   ChatMessage,
   ChatSessionModel,
   ChatToolCallSegment,
   RunCompletedEventData,
   RunPausedEventData,
   RunTokenUsage,
   RunUsageEventData,
   SessionTitleChangedEventData,
   SimpleRunEvent,
   ToolCall,
   ToolCallCompletedEventData,
   ToolCallStartedEventData
} from "@kontext-tech/schema";
import type { ChatSessionState } from "./chatSessionStore";
import type { StoreContext } from "./storeContextTypes";
import { reduceArtifactEvent } from "./artifactRuntimeReducer";
import {
   isReasoningSegment,
   isTextSegment,
   isToolCallSegment
} from "../types/chat";
import {
   createErrorSegment,
   createReasoningSegment,
   createTextSegment
} from "./messageSegments";

export type SendMessage = (
   message: string,
   options?: {
      onRunPaused?: (
         event: SimpleRunEvent
      ) => Promise<ToolCall | ToolCall[] | void>;
   }
) => Promise<void>;

/** Append an error segment to the assistant message and mark the turn failed. */
function markAiMessageError(
   state: ChatSessionState,
   aiMessageId: string,
   errorMessage: string
): void {
   const currentMessage = state.messages.find(
      (message) => message.id === aiMessageId
   );
   const segments = currentMessage
      ? [...currentMessage.segments, createErrorSegment(errorMessage)]
      : [createErrorSegment(errorMessage)];
   state.updateMessage(aiMessageId, {
      segments,
      status: "error",
      error: errorMessage
   });
   state.setLoading(false);
   state.setError(errorMessage);
}

/**
 * Builds the `sendMessage` streaming action against the provided store context.
 */
export function createSendMessage(ctx: StoreContext): SendMessage {
   const { get, set } = ctx;

   return async (message, options) => {
      if (!message.trim()) {
         return;
      }

      const trimmedMessage = message.trim();
      const state = get();

      // Add to history
      state.addToHistory(trimmedMessage);

      // Add user message to chat
      const userMessage: ChatMessage = {
         id: `user-${Date.now()}`,
         type: "user",
         segments: [createTextSegment(trimmedMessage)],
         status: "completed"
      };

      state.addMessage(userMessage);

      // Add initial loading message for AI response
      const aiMessageId = `ai-${Date.now()}`;
      const loadingMessage: ChatMessage = {
         id: aiMessageId,
         type: "assistant",
         status: "loading",
         segments: []
      };

      state.addMessage(loadingMessage);
      state.setLoading(true);

      try {
         const { chatService, projectId, chatSession } = get();
         if (!chatService) {
            throw new Error(
               translate("chat", "errors.serviceNotInitializedSend")
            );
         }
         if (!projectId) {
            throw new Error(translate("chat", "errors.projectNotInitialized"));
         }

         const sessionId = chatSession?.id;
         if (!sessionId) {
            throw new Error(translate("chat", "errors.sessionRequiredToSend"));
         }

         let nextToolOutputs: ToolCall[] | undefined = undefined;
         let nextRunId: string | undefined = undefined;
         let iteration = 0;
         // Per-model-call usage streams live; run_completed finalizes context
         // and aggregates metadata without adding token deltas again.
         let streamedRootInbound = 0;
         let streamedRootOutbound = 0;
         let streamedRootCacheRead = 0;

         const getAiMessage = () =>
            get().messages.find((m: ChatMessage) => m.id === aiMessageId);

         const ensureStreamingStatus = () => {
            const current = getAiMessage();
            if (current?.status === "loading") {
               state.updateMessage(aiMessageId, {
                  status: "streaming"
               });
            }
         };

         const updateAiSegments = (segments: ChatMessage["segments"]) => {
            state.updateMessage(aiMessageId, { segments });
         };

         const sumTokenUsage = (
            base: RunTokenUsage,
            delta: RunTokenUsage
         ): RunTokenUsage => ({
            ...base,
            inputTokens: (base.inputTokens ?? 0) + (delta.inputTokens ?? 0),
            outputTokens: (base.outputTokens ?? 0) + (delta.outputTokens ?? 0),
            totalTokens: (base.totalTokens ?? 0) + (delta.totalTokens ?? 0),
            cacheReadTokens:
               (base.cacheReadTokens ?? 0) + (delta.cacheReadTokens ?? 0)
         });

         const withTokenDelta = (
            currentSession: ChatSessionModel,
            usage: RunTokenUsage
         ): ChatSessionModel => ({
            ...currentSession,
            tokensInbound:
               (currentSession.tokensInbound ?? 0) + (usage.inputTokens ?? 0),
            tokensOutbound:
               (currentSession.tokensOutbound ?? 0) + (usage.outputTokens ?? 0),
            cacheReadTokens:
               (currentSession.cacheReadTokens ?? 0) +
               (usage.cacheReadTokens ?? 0)
         });

         const withRootTurnUsage = (
            currentSession: ChatSessionModel,
            usage: RunTokenUsage | null | undefined
         ): ChatSessionModel => {
            if (!usage) {
               return currentSession;
            }
            return {
               ...currentSession,
               lastTurnTokensInbound:
                  usage.inputTokens ??
                  currentSession.lastTurnTokensInbound ??
                  null,
               lastTurnTokensOutbound:
                  usage.outputTokens ??
                  currentSession.lastTurnTokensOutbound ??
                  null,
               contextTokens:
                  usage.contextTokens ?? currentSession.contextTokens ?? null,
               lastTurnCacheReadTokens:
                  usage.cacheReadTokens ??
                  currentSession.lastTurnCacheReadTokens ??
                  null
            };
         };

         // Stack of tool call IDs that are currently "open" for delegation
         const delegationStack: string[] = [];

         const toolCallStartedAt = new Map<string, number>();

         const recordToolCallDuration = (
            toolCallId: string | null | undefined
         ) => {
            if (!toolCallId) {
               return;
            }
            const startedAt = toolCallStartedAt.get(toolCallId);
            if (startedAt === undefined) {
               return;
            }
            toolCallStartedAt.delete(toolCallId);
            const durationMs = Math.max(0, Date.now() - startedAt);
            set((currentState) => ({
               toolCallDurations: {
                  ...currentState.toolCallDurations,
                  [toolCallId]: durationMs
               }
            }));
         };

         const attachSubAgentUsage = (
            usage: RunTokenUsage | null | undefined,
            agentName?: string | null,
            accumulate = false
         ) => {
            if (!usage && !agentName) {
               return;
            }
            const currentMessage = getAiMessage();
            if (!currentMessage) {
               return;
            }
            const parentId =
               delegationStack.length > 0
                  ? delegationStack[delegationStack.length - 1]
                  : undefined;
            if (!parentId) {
               return;
            }
            const updated = currentMessage.segments.map((segment) => {
               if (
                  isToolCallSegment(segment) &&
                  segment.toolCallId === parentId
               ) {
                  const nextUsage =
                     usage && accumulate && segment.usage
                        ? sumTokenUsage(segment.usage, usage)
                        : usage;
                  return {
                     ...segment,
                     ...(nextUsage ? { usage: nextUsage } : {}),
                     ...(agentName ? { agentName } : {})
                  };
               }
               return segment;
            });
            updateAiSegments(updated);
         };

         const accumulateStreamedUsage = (
            usageData: RunUsageEventData | null | undefined
         ) => {
            const usage = usageData?.usage;
            if (!usage) {
               return;
            }
            const currentSession = get().chatSession;
            if (!currentSession || currentSession.id !== sessionId) {
               return;
            }
            const nextSession = withTokenDelta(currentSession, usage);
            if (usageData?.parentRunId) {
               state.setChatSession(nextSession);
               attachSubAgentUsage(usage, usageData.agentName, true);
               return;
            }
            streamedRootInbound += usage.inputTokens ?? 0;
            streamedRootOutbound += usage.outputTokens ?? 0;
            streamedRootCacheRead += usage.cacheReadTokens ?? 0;
            state.setChatSession(
               withRootTurnUsage(nextSession, {
                  inputTokens: streamedRootInbound,
                  outputTokens: streamedRootOutbound,
                  cacheReadTokens: streamedRootCacheRead,
                  contextTokens:
                     usage.inputTokens != null && usage.outputTokens != null
                        ? usage.inputTokens + usage.outputTokens
                        : (currentSession.contextTokens ?? undefined)
               })
            );
         };

         const handleRunContent = (event: SimpleRunEvent) => {
            const currentMessage = getAiMessage();
            if (!currentMessage) {
               return;
            }

            const parentId =
               delegationStack.length > 0
                  ? delegationStack[delegationStack.length - 1]
                  : undefined;

            const newContent = event.content || "";
            const reasoningContent = event.reasoning || "";

            if (!newContent && !reasoningContent) return;

            const result = [...currentMessage.segments];

            if (newContent) {
               const last = result[result.length - 1];
               if (last && isTextSegment(last) && last.parentId === parentId) {
                  result[result.length - 1] = {
                     ...last,
                     content: last.content + newContent
                  };
               } else {
                  result.push(
                     createTextSegment(newContent, undefined, parentId)
                  );
               }
            }

            if (reasoningContent) {
               const last = result[result.length - 1];
               if (
                  last &&
                  isReasoningSegment(last) &&
                  last.parentId === parentId
               ) {
                  result[result.length - 1] = {
                     ...last,
                     content: last.content + reasoningContent
                  };
               } else {
                  result.push(
                     createReasoningSegment(
                        reasoningContent,
                        undefined,
                        parentId
                     )
                  );
               }
            }

            updateAiSegments(result);
         };

         const handleRunError = (event: SimpleRunEvent) => {
            const errorDetails = event.errorDetails;
            const errorMessage =
               errorDetails ||
               event.content ||
               translate("chat", "errors.anErrorOccurred");
            console.error("AI streaming error:", errorMessage);

            const currentMessage = getAiMessage();
            if (!currentMessage) return;

            const parentId =
               delegationStack.length > 0
                  ? delegationStack[delegationStack.length - 1]
                  : undefined;

            const segments = [...currentMessage.segments];
            segments.push(
               createErrorSegment(errorMessage, undefined, parentId)
            );

            state.updateMessage(aiMessageId, {
               segments,
               status: "error",
               error: errorMessage
            });
            state.setLoading(false);
         };

         const handleToolCallStarted = (
            toolCallData: ToolCallStartedEventData
         ) => {
            const tool = toolCallData?.tool;
            if (!tool) return;

            const currentMessage = getAiMessage();
            if (!currentMessage) return;

            const parentId =
               delegationStack.length > 0
                  ? delegationStack[delegationStack.length - 1]
                  : undefined;

            const toolCallId =
               tool.toolCallId ||
               `tool-${Date.now()}-${iteration}-${
                  currentMessage.segments.length
               }`;

            const toolCall: ChatToolCallSegment = {
               segmentType: "tool_call",
               parentId,
               toolCallId,
               toolName: tool.toolName || "unknown tool",
               toolArgs: tool.toolArgs,
               status: "started"
            };
            toolCallStartedAt.set(toolCallId, Date.now());

            // If it's a delegation tool, push to stack
            if (isDelegationTool(tool.toolName)) {
               delegationStack.push(toolCallId);
            }

            updateAiSegments([...currentMessage.segments, toolCall]);
         };

         const handleToolCallCompleted = (
            toolCallData: ToolCallCompletedEventData
         ) => {
            const tool = toolCallData?.tool;
            if (!tool) return;

            const currentMessage = getAiMessage();
            if (!currentMessage) return;

            const {
               toolCallId: completedId,
               toolName: completedName,
               toolCallError,
               toolArgs,
               result
            } = tool;

            const status = toolCallError
               ? ("error" as const)
               : ("completed" as const);

            // If it's on the stack, pop it
            if (completedId && delegationStack.includes(completedId)) {
               const idx = delegationStack.indexOf(completedId);
               if (idx !== -1) {
                  delegationStack.splice(idx, 1);
               }
            }

            let durationToolCallId = completedId;
            if (!durationToolCallId) {
               const startedSegment = currentMessage.segments.find(
                  (segment): segment is ChatToolCallSegment =>
                     isToolCallSegment(segment) &&
                     segment.status === "started" &&
                     segment.toolName === completedName
               );
               durationToolCallId = startedSegment?.toolCallId;
            }
            recordToolCallDuration(durationToolCallId);

            const updated = currentMessage.segments.map((s) => {
               if (isToolCallSegment(s)) {
                  const isMatch = completedId
                     ? s.toolCallId === completedId
                     : s.toolName === completedName && s.status === "started";

                  if (isMatch) {
                     return {
                        ...s,
                        status,
                        toolCallError,
                        toolArgs: toolArgs || s.toolArgs,
                        result
                     };
                  }
               }
               return s;
            });

            updateAiSegments(updated);
         };

         const handleArtifactEvent = (
            artifactEventData: ArtifactChangedEventData
         ) => {
            set((currentState) =>
               reduceArtifactEvent(currentState, artifactEventData)
            );
         };

         while (true) {
            // Force streaming status on subsequent iterations (e.g. after tool execution)
            if (iteration > 0) {
               state.updateMessage(aiMessageId, {
                  status: "streaming"
               });
            }

            const toolOutputsToUse = nextToolOutputs;
            const runIdToUse = nextRunId;
            nextToolOutputs = undefined; // Reset for this iteration
            nextRunId = undefined; // Reset for this iteration

            if (!chatService.chatStream) {
               throw new Error(
                  translate("chat", "errors.streamingNotSupported")
               );
            }

            await chatService.chatStream(
               projectId,
               sessionId,
               iteration === 0 ? trimmedMessage : "",
               {
                  toolOutputs: toolOutputsToUse,
                  runId: runIdToUse,
                  onEvent: async (event: SimpleRunEvent) => {
                     ensureStreamingStatus();

                     switch (event.eventType) {
                        case RunEvent.content_delta:
                           handleRunContent(event);
                           break;
                        case RunEvent.run_completed: {
                           const completedData = event.eventData as
                              RunCompletedEventData | null | undefined;
                           if (completedData?.parentRunId) {
                              attachSubAgentUsage(
                                 completedData.usage,
                                 completedData.agentName
                              );
                              break;
                           }
                           state.updateMessage(aiMessageId, {
                              status: "completed"
                           });
                           if (completedData?.usage) {
                              const currentSession = get().chatSession;
                              if (
                                 currentSession &&
                                 currentSession.id === sessionId
                              ) {
                                 state.setChatSession(
                                    withRootTurnUsage(
                                       currentSession,
                                       completedData.usage
                                    )
                                 );
                              }
                           }
                           break;
                        }
                        case RunEvent.run_usage: {
                           accumulateStreamedUsage(
                              event.eventData as
                                 RunUsageEventData | null | undefined
                           );
                           break;
                        }
                        case RunEvent.run_paused: {
                           const pauseData =
                              event.eventData as RunPausedEventData;

                           // Ensure tool-call segments exist for externally-executed tools.
                           // Depending on streaming order, tool_call_started may not arrive before
                           // run_paused, so we render missing segments here as well.
                           if (pauseData?.toolCalls?.length) {
                              const currentMessage = getAiMessage();
                              if (currentMessage) {
                                 const existingIds = new Set(
                                    currentMessage.segments
                                       .filter(isToolCallSegment)
                                       .map((s) => s.toolCallId)
                                       .filter((id): id is string => !!id)
                                 );

                                 const parentId =
                                    delegationStack.length > 0
                                       ? delegationStack[
                                            delegationStack.length - 1
                                         ]
                                       : undefined;

                                 let didAdd = false;
                                 const result = [...currentMessage.segments];
                                 const toolCalls = pauseData?.toolCalls || [];

                                 for (
                                    let index = 0;
                                    index < toolCalls.length;
                                    index += 1
                                 ) {
                                    const toolCall = toolCalls[index];
                                    const toolCallId = toolCall.toolCallId;
                                    if (
                                       toolCallId &&
                                       existingIds.has(toolCallId)
                                    ) {
                                       continue;
                                    }

                                    // Keep the pause payload and the rendered
                                    // segment in sync so inline approval cards
                                    // can target the segment even when the
                                    // backend omitted the tool call id.
                                    const resolvedToolCallId =
                                       toolCallId ||
                                       `tool-${Date.now()}-${iteration}-${index}`;
                                    toolCall.toolCallId = resolvedToolCallId;
                                    if (
                                       !toolCallStartedAt.has(
                                          resolvedToolCallId
                                       )
                                    ) {
                                       toolCallStartedAt.set(
                                          resolvedToolCallId,
                                          Date.now()
                                       );
                                    }

                                    const toolCallSegment: ChatToolCallSegment =
                                       {
                                          segmentType: "tool_call",
                                          parentId,
                                          toolCallId: resolvedToolCallId,
                                          toolName:
                                             toolCall.toolName ||
                                             "unknown tool",
                                          toolArgs: toolCall.toolArgs,
                                          status: "started"
                                       };
                                    result.push(toolCallSegment);
                                    didAdd = true;
                                 }

                                 if (didAdd) {
                                    updateAiSegments(result);
                                 }
                              }
                           }

                           if (pauseData && options?.onRunPaused) {
                              // Capture run ID for resume
                              if (pauseData.runId) {
                                 nextRunId = pauseData.runId;
                              }

                              const result = await options.onRunPaused(event);
                              if (result) {
                                 nextToolOutputs = Array.isArray(result)
                                    ? result
                                    : [result];

                                 // Optimistic UI: mark the tool call segment(s) as completed/error
                                 // immediately after client-side execution finishes.
                                 const currentMessage = getAiMessage();
                                 if (currentMessage) {
                                    const outputs = nextToolOutputs;
                                    for (const segment of currentMessage.segments) {
                                       if (!isToolCallSegment(segment)) {
                                          continue;
                                       }
                                       const match = outputs.find(
                                          (output) =>
                                             output.toolCallId &&
                                             segment.toolCallId ===
                                                output.toolCallId
                                       );
                                       if (match) {
                                          recordToolCallDuration(
                                             segment.toolCallId
                                          );
                                       }
                                    }
                                    const updated = currentMessage.segments.map(
                                       (segment) => {
                                          if (!isToolCallSegment(segment)) {
                                             return segment;
                                          }

                                          const match = outputs.find(
                                             (o) =>
                                                o.toolCallId &&
                                                segment.toolCallId ===
                                                   o.toolCallId
                                          );
                                          if (match) {
                                             const toolStatus =
                                                match.toolCallError
                                                   ? ("error" as const)
                                                   : ("completed" as const);

                                             return {
                                                ...segment,
                                                status: toolStatus,
                                                toolCallError:
                                                   match.toolCallError,
                                                result: match.result
                                             };
                                          }

                                          return segment;
                                       }
                                    );

                                    updateAiSegments(updated);
                                 }
                              }
                           }
                           break;
                        }
                        case RunEvent.run_error:
                           handleRunError(event);
                           break;
                        case RunEvent.tool_call_started:
                           handleToolCallStarted(
                              event.eventData as ToolCallStartedEventData
                           );
                           break;
                        case RunEvent.tool_call_completed: {
                           const toolCallData =
                              event.eventData as ToolCallCompletedEventData;
                           handleToolCallCompleted(toolCallData);
                           break;
                        }
                        case RunEvent.artifact_changed: {
                           const artifactEventData =
                              event.eventData as ArtifactChangedEventData;
                           if (artifactEventData?.artifact) {
                              handleArtifactEvent(artifactEventData);
                           }
                           break;
                        }
                        case RunEvent.session_title_changed: {
                           const titleData = event.eventData as
                              SessionTitleChangedEventData | null | undefined;
                           if (!titleData?.title) {
                              break;
                           }
                           const currentSession = get().chatSession;
                           if (
                              currentSession &&
                              currentSession.id === sessionId
                           ) {
                              const nextSession = titleData.usage
                                 ? withTokenDelta(
                                      currentSession,
                                      titleData.usage
                                   )
                                 : currentSession;
                              state.setChatSession({
                                 ...nextSession,
                                 sessionName: titleData.title,
                                 titleSource: "auto"
                              });
                           }
                           set({
                              recentSessions: get().recentSessions.map(
                                 (session) =>
                                    session.id === sessionId
                                       ? {
                                            ...session,
                                            sessionName: titleData.title,
                                            titleSource: "auto"
                                         }
                                       : session
                              )
                           });
                           break;
                        }
                        default:
                           break;
                     }
                  },

                  onError: (error: Error) => {
                     markAiMessageError(get(), aiMessageId, error.message);
                  }
               }
            );

            if (!nextToolOutputs) {
               break;
            }

            iteration++;
         }

         state.setLoading(false);
      } catch (error) {
         console.error("Error sending message:", error);
         const errMsg =
            error instanceof Error
               ? error.message
               : translate("chat", "errors.unexpectedError");
         markAiMessageError(get(), aiMessageId, errMsg);
      }
   };
}
