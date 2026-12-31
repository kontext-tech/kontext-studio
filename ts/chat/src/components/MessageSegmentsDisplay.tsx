import { LoadingOutlined } from "@kontext-tech/icons";
import { useTranslation } from "@kontext-tech/i18n";
import type { Artifact } from "@kontext-tech/schema";
import { Alert, Flex, theme } from "antd";
import React from "react";
import { useChatSessionStore } from "../stores/chatSessionStore";
import type {
   ChatMessageSegment,
   ChatMessageStatus,
   ChatMessageType,
   ChatToolCallSegment
} from "../types/chat";
import {
   isChatErrorSegment,
   isReasoningSegment,
   isTextSegment,
   isToolCallSegment
} from "../types/chat";
import { getToolCallVisualStatus } from "../utils/toolResult";
import { isDelegationTool } from "../utils/toolNameUtils";
import MarkdownRenderer, {
   type MarkdownImageBlobResolver
} from "./MarkdownRenderer";
import ReasoningBlock from "./ReasoningBlock";
import ToolCallDisplay from "./ToolCallDisplay";
import ToolCallGroup from "./ToolCallGroup";

export interface MessageSegmentsDisplayProps {
   segments: ChatMessageSegment[];
   allSegments?: ChatMessageSegment[];
   messageType?: ChatMessageType;
   status?: ChatMessageStatus;
   isLast?: boolean;
   nested?: boolean;
   resolveImageBlob?: MarkdownImageBlobResolver;
   artifacts?: readonly Artifact[];
   onOpenArtifact?: (artifactId: string) => void;
}

type RenderItem =
   | { kind: "text"; key: string; content: string }
   | { kind: "reasoning"; key: string; content: string }
   | { kind: "tool"; key: string; toolCall: ChatToolCallSegment }
   | { kind: "toolGroup"; key: string; toolCalls: ChatToolCallSegment[] }
   | { kind: "error"; key: string; details: string };

const EMPTY_DURATIONS: Record<string, number> = {};

const MessageSegmentsDisplay: React.FC<MessageSegmentsDisplayProps> = ({
   segments,
   allSegments = segments,
   messageType = "assistant",
   status,
   isLast = false,
   nested = false,
   resolveImageBlob,
   artifacts,
   onOpenArtifact
}) => {
   const { token } = theme.useToken();
   const { t } = useTranslation("chat");
   const isLoading = useChatSessionStore((state) => state.isLoading);
   const pendingPythonApproval = useChatSessionStore(
      (state) => state.pendingPythonApproval
   );
   const resolvePythonExecutionApproval = useChatSessionStore(
      (state) => state.resolvePythonExecutionApproval
   );
   const toolCallDurations = useChatSessionStore(
      (state) => state.toolCallDurations ?? EMPTY_DURATIONS
   );

   const visibleSegments = nested
      ? segments
      : segments.filter((segment) => !segment.parentId);

   const blocks: RenderItem[] = [];
   let currentText = "";
   let currentTextKey = "";
   let currentReasoning = "";
   let currentReasoningKey = "";

   const flushText = () => {
      if (!currentText) {
         return;
      }
      blocks.push({
         kind: "text",
         key: currentTextKey,
         content: currentText
      });
      currentText = "";
   };

   const flushReasoning = () => {
      if (!currentReasoning) {
         return;
      }
      blocks.push({
         kind: "reasoning",
         key: currentReasoningKey,
         content: currentReasoning
      });
      currentReasoning = "";
   };

   visibleSegments.forEach((segment, index) => {
      if (typeof segment === "string" || isTextSegment(segment)) {
         flushReasoning();
         if (!currentText) {
            currentTextKey = `text-${index}`;
         }
         currentText +=
            typeof segment === "string" ? segment : segment.content || "";
         return;
      }

      if (isReasoningSegment(segment)) {
         flushText();
         if (!currentReasoning) {
            currentReasoningKey = `reasoning-${index}`;
         }
         currentReasoning += segment.content || "";
         return;
      }

      flushText();
      flushReasoning();

      if (isToolCallSegment(segment)) {
         blocks.push({
            kind: "tool",
            key: `toolcall-${segment.toolCallId ?? index}`,
            toolCall: segment
         });
      } else if (isChatErrorSegment(segment)) {
         blocks.push({
            kind: "error",
            key: `error-${index}`,
            details: String(segment.errorDetails)
         });
      }
   });
   flushText();
   flushReasoning();

   const parentIds = new Set(
      allSegments
         .map((segment) => segment.parentId)
         .filter((parentId): parentId is string => Boolean(parentId))
   );

   const isGroupable = (toolCall: ChatToolCallSegment): boolean =>
      !isDelegationTool(toolCall.toolName) &&
      getToolCallVisualStatus(toolCall) === "success" &&
      !parentIds.has(toolCall.toolCallId ?? "");

   const renderItems: RenderItem[] = [];
   let group: ChatToolCallSegment[] = [];
   let groupKey = "";

   const flushGroup = () => {
      if (group.length === 1) {
         renderItems.push({
            kind: "tool",
            key: `toolcall-${group[0].toolCallId ?? groupKey}`,
            toolCall: group[0]
         });
      } else if (group.length > 1) {
         renderItems.push({
            kind: "toolGroup",
            key: `group-${groupKey}`,
            toolCalls: group
         });
      }
      group = [];
      groupKey = "";
   };

   for (const block of blocks) {
      if (block.kind === "tool" && isGroupable(block.toolCall)) {
         if (group.length === 0) {
            groupKey = block.key;
         }
         group.push(block.toolCall);
      } else {
         flushGroup();
         renderItems.push(block);
      }
   }
   flushGroup();

   const isStreamingMessage =
      messageType === "assistant" &&
      (status === "streaming" || status === "loading" || (isLoading && isLast));
   const streamingTail = isStreamingMessage && (isLast || nested);
   const lastItem = renderItems[renderItems.length - 1];
   const activeReasoningKey =
      streamingTail && lastItem?.kind === "reasoning" ? lastItem.key : null;
   const lastIsActiveTool =
      lastItem?.kind === "tool" &&
      getToolCallVisualStatus(lastItem.toolCall) === "running";
   const lastIsPendingApproval =
      lastItem?.kind === "tool" &&
      Boolean(
         lastItem.toolCall.toolCallId &&
         pendingPythonApproval?.segmentToolCallId ===
            lastItem.toolCall.toolCallId
      );
   const showWorking =
      streamingTail &&
      !activeReasoningKey &&
      !lastIsActiveTool &&
      !lastIsPendingApproval;

   return (
      <>
         {renderItems.map((item) => {
            switch (item.kind) {
               case "text":
                  return messageType === "user" ? (
                     <span key={item.key}>{item.content}</span>
                  ) : (
                     <MarkdownRenderer
                        key={item.key}
                        content={item.content}
                        resolveImageBlob={resolveImageBlob}
                        compact
                     />
                  );
               case "reasoning":
                  return (
                     <ReasoningBlock
                        key={item.key}
                        content={item.content}
                        active={activeReasoningKey === item.key}
                        nested={nested}
                     />
                  );
               case "tool": {
                  const { toolCall } = item;
                  const matchingApproval =
                     pendingPythonApproval &&
                     toolCall.toolCallId &&
                     pendingPythonApproval.segmentToolCallId ===
                        toolCall.toolCallId
                        ? pendingPythonApproval
                        : null;
                  return (
                     <ToolCallDisplay
                        key={item.key}
                        toolCall={toolCall}
                        allSegments={allSegments}
                        resolveImageBlob={resolveImageBlob}
                        artifacts={artifacts}
                        onOpenArtifact={onOpenArtifact}
                        nested={nested}
                        durationMs={
                           toolCall.toolCallId
                              ? toolCallDurations[toolCall.toolCallId]
                              : undefined
                        }
                        pendingApproval={matchingApproval}
                        onResolveApproval={resolvePythonExecutionApproval}
                        renderNestedSegments={({
                           nestedSegments,
                           allSegments: nextAllSegments,
                           toolCall: parentToolCall
                        }) => (
                           <MessageSegmentsDisplay
                              segments={nestedSegments}
                              allSegments={nextAllSegments}
                              status={
                                 parentToolCall.status === "started"
                                    ? "streaming"
                                    : "completed"
                              }
                              messageType="assistant"
                              nested={true}
                              resolveImageBlob={resolveImageBlob}
                              artifacts={artifacts}
                              onOpenArtifact={onOpenArtifact}
                           />
                        )}
                     />
                  );
               }
               case "toolGroup":
                  return (
                     <ToolCallGroup
                        key={item.key}
                        toolCalls={item.toolCalls}
                        allSegments={allSegments}
                        resolveImageBlob={resolveImageBlob}
                        artifacts={artifacts}
                        onOpenArtifact={onOpenArtifact}
                        toolCallDurations={toolCallDurations}
                     />
                  );
               case "error":
                  return (
                     <div key={item.key} style={{ marginTop: 8 }}>
                        <Alert
                           type="error"
                           description={item.details}
                           showIcon
                           banner
                        />
                     </div>
                  );
               default:
                  return null;
            }
         })}
         {showWorking && (
            <Flex justify="start" style={{ marginTop: 8 }} gap="small">
               <LoadingOutlined spin style={{ color: token.colorPrimary }} />
               <span>{t("messageSegments.working")}</span>
            </Flex>
         )}
      </>
   );
};

export default MessageSegmentsDisplay;
