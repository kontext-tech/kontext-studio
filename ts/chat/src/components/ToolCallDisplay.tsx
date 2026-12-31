import {
   CheckOutlined,
   CloseOutlined,
   LoadingOutlined,
   RightOutlined
} from "@kontext-tech/icons";
import { useTranslation } from "@kontext-tech/i18n";
import type { Artifact } from "@kontext-tech/schema";
import { Alert, Button, Flex, Typography, theme } from "antd";
import React, { useMemo, useState } from "react";
import type {
   ChatMessageSegment,
   ChatToolCallSegment,
   PendingPythonApproval,
   PythonExecutionApprovalDecision
} from "../types/chat";
import { isToolCallSegment } from "../types/chat";
import { useInstallMissingPythonPackage } from "../hooks/useInstallMissingPythonPackage";
import { findMissingPythonModule } from "../utils/pythonMissingModule";
import { getToolDisplayName, isDelegationTool } from "../utils/toolNameUtils";
import {
   getToolCallVisualStatus,
   hasToolArguments,
   parseToolResultRecord
} from "../utils/toolResult";
import { summarizeToolCall } from "../utils/toolResultSummary";
import { formatExactTokenPair, formatTokenPair } from "../utils/tokenUsage";
import MarkdownRenderer, {
   type MarkdownImageBlobResolver
} from "./MarkdownRenderer";
import PythonApprovalCard from "./PythonApprovalCard";
import ToolArgumentsView from "./ToolArgumentsView";
import ToolResultView from "./ToolResultView";

interface ToolCallDisplayProps {
   toolCall: ChatToolCallSegment;
   allSegments: ChatMessageSegment[];
   resolveImageBlob?: MarkdownImageBlobResolver;
   artifacts?: readonly Artifact[];
   onOpenArtifact?: (artifactId: string) => void;
   nested?: boolean;
   durationMs?: number;
   pendingApproval?: PendingPythonApproval | null;
   onResolveApproval?: (decision: PythonExecutionApprovalDecision) => void;
   renderNestedSegments?: (params: {
      nestedSegments: ChatMessageSegment[];
      allSegments: ChatMessageSegment[];
      toolCall: ChatToolCallSegment;
   }) => React.ReactNode;
}

const { Text } = Typography;
const { useToken } = theme;

const formatDuration = (durationMs: number): string => {
   if (!Number.isFinite(durationMs) || durationMs < 0) {
      return "";
   }
   if (durationMs < 1000) {
      return `${Math.round(durationMs)}ms`;
   }
   if (durationMs < 60_000) {
      const seconds = durationMs / 1000;
      return `${seconds < 10 ? seconds.toFixed(1) : Math.round(seconds)}s`;
   }
   return `${Math.floor(durationMs / 60_000)}m ${Math.round(
      (durationMs % 60_000) / 1000
   )}s`;
};

const ToolCallDisplay: React.FC<ToolCallDisplayProps> = ({
   toolCall,
   allSegments,
   renderNestedSegments,
   resolveImageBlob,
   artifacts,
   onOpenArtifact,
   nested = false,
   durationMs,
   pendingApproval,
   onResolveApproval
}) => {
   const { token } = useToken();
   const { t } = useTranslation("chat");
   const { install, installingModule } = useInstallMissingPythonPackage();
   const isDelegation = isDelegationTool(toolCall.toolName);
   const visualStatus = getToolCallVisualStatus(toolCall);
   const failed = visualStatus === "failed";
   const resultRecord = useMemo(
      () => parseToolResultRecord(toolCall.result),
      [toolCall.result]
   );
   const resultShowsFailure = resultRecord?.success === false;
   const hasArguments = hasToolArguments(toolCall.toolArgs);
   const resultText =
      toolCall.result == null
         ? null
         : typeof toolCall.result === "string"
           ? toolCall.result
           : JSON.stringify(toolCall.result);
   const missingModule =
      toolCall.status === "started"
         ? null
         : findMissingPythonModule(toolCall.toolCallError, resultText);
   const nestedSegments = useMemo(
      () =>
         toolCall.toolCallId
            ? allSegments.filter(
                 (segment) => segment.parentId === toolCall.toolCallId
              )
            : [],
      [allSegments, toolCall.toolCallId]
   );
   const hasNested = nestedSegments.length > 0;
   const stepCount = nestedSegments.filter(isToolCallSegment).length;
   const expandable =
      hasArguments ||
      toolCall.result != null ||
      Boolean(toolCall.toolCallError) ||
      hasNested ||
      toolCall.usage != null;

   const [expanded, setExpanded] = useState(
      failed || ((isDelegation || hasNested) && toolCall.status === "started")
   );
   const [hovered, setHovered] = useState(false);
   const [prevStatus, setPrevStatus] = useState(toolCall.status);
   const [prevFailed, setPrevFailed] = useState(failed);

   if (toolCall.status !== prevStatus || failed !== prevFailed) {
      setPrevStatus(toolCall.status);
      setPrevFailed(failed);
      if (failed) {
         setExpanded(true);
      } else if (toolCall.status === "completed") {
         setExpanded(false);
      }
   }

   const displayName = getToolDisplayName(toolCall.toolName);
   const summary = summarizeToolCall(toolCall);
   const agentLabel = toolCall.agentName?.trim() || t("toolCall.subAgent");
   const delegationTitle = t("toolCall.delegatedTo", { agent: agentLabel });
   const primaryLabel = isDelegation
      ? delegationTitle
      : (summary ?? displayName);

   let secondaryLabel: string | null = null;
   if (isDelegation) {
      if (failed && summary) {
         secondaryLabel = summary;
      } else if (toolCall.status !== "started" && stepCount > 0) {
         secondaryLabel = t("toolCall.stepCount", { count: stepCount });
      }
   }

   const usage = toolCall.usage;
   const hasUsage =
      usage != null &&
      ((usage.inputTokens ?? 0) > 0 || (usage.outputTokens ?? 0) > 0);
   const usageLabel = hasUsage
      ? formatTokenPair(usage.inputTokens ?? 0, usage.outputTokens ?? 0)
      : null;
   const usageTitle = hasUsage
      ? formatExactTokenPair(usage.inputTokens ?? 0, usage.outputTokens ?? 0)
      : undefined;

   const renderStatusIcon = () => {
      if (visualStatus === "failed") {
         return <CloseOutlined style={{ color: token.colorError }} />;
      }
      if (visualStatus === "running") {
         return <LoadingOutlined spin style={{ color: token.colorPrimary }} />;
      }
      return <CheckOutlined style={{ color: token.colorSuccess }} />;
   };

   const ellipsisStyle: React.CSSProperties = {
      minWidth: 0,
      overflow: "hidden",
      textOverflow: "ellipsis",
      whiteSpace: "nowrap"
   };

   const primaryTitle = isDelegation
      ? primaryLabel
      : (toolCall.toolName ?? primaryLabel);

   return (
      <div
         style={{
            marginBottom: nested ? 4 : token.marginXS,
            marginTop: nested ? 4 : token.marginXS
         }}
      >
         <button
            type="button"
            disabled={!expandable}
            aria-expanded={expandable ? expanded : undefined}
            onClick={() => {
               if (expandable) {
                  setExpanded((previous) => !previous);
               }
            }}
            onMouseEnter={() => setHovered(true)}
            onMouseLeave={() => setHovered(false)}
            style={{
               display: "flex",
               alignItems: "center",
               justifyContent: "space-between",
               gap: token.paddingXS,
               width: "100%",
               padding: `${token.paddingXXS + 2}px ${token.paddingXS}px`,
               border: "none",
               textAlign: "left",
               font: "inherit",
               backgroundColor:
                  hovered && expandable
                     ? token.colorFillSecondary
                     : token.colorFillTertiary,
               borderRadius: token.borderRadiusSM,
               cursor: expandable ? "pointer" : "default"
            }}
         >
            <span
               style={{
                  display: "flex",
                  alignItems: "center",
                  gap: token.paddingXS,
                  minWidth: 0,
                  flex: 1
               }}
            >
               {renderStatusIcon()}
               <span
                  style={{
                     display: "flex",
                     flexDirection: "column",
                     minWidth: 0,
                     flex: 1
                  }}
               >
                  <Text
                     strong
                     title={primaryTitle}
                     style={{
                        fontSize: token.fontSize,
                        color: failed ? token.colorError : undefined,
                        ...ellipsisStyle
                     }}
                  >
                     {primaryLabel}
                  </Text>
                  {secondaryLabel && (
                     <Text
                        type="secondary"
                        title={secondaryLabel}
                        style={{
                           fontSize: token.fontSizeSM,
                           ...ellipsisStyle
                        }}
                     >
                        {secondaryLabel}
                     </Text>
                  )}
               </span>
            </span>
            <span
               style={{
                  display: "inline-flex",
                  alignItems: "center",
                  gap: token.paddingXXS,
                  flexShrink: 0
               }}
            >
               {durationMs != null && (
                  <Text
                     type="secondary"
                     data-testid="tool-call-duration"
                     style={{ fontSize: token.fontSizeSM }}
                  >
                     {formatDuration(durationMs)}
                  </Text>
               )}
               {expandable && (
                  <RightOutlined
                     rotate={expanded ? 90 : 0}
                     style={{
                        fontSize: "10px",
                        color: token.colorTextSecondary,
                        flexShrink: 0
                     }}
                  />
               )}
            </span>
         </button>
         {missingModule && (
            <Alert
               type="warning"
               showIcon
               style={{ marginTop: token.marginXXS }}
               message={t("toolCall.missingPackageMessage", {
                  module: missingModule
               })}
               description={t("toolCall.missingPackageDescription")}
               action={
                  <Button
                     size="small"
                     type="primary"
                     loading={installingModule === missingModule}
                     onClick={() => void install(missingModule)}
                  >
                     {t("actions.install", { module: missingModule })}
                  </Button>
               }
            />
         )}
         {pendingApproval && onResolveApproval && (
            <PythonApprovalCard
               approval={pendingApproval}
               artifacts={artifacts}
               onResolve={onResolveApproval}
            />
         )}
         {expanded && (
            <div
               style={{
                  marginTop: 4,
                  padding: `${token.paddingXS}px ${token.paddingSM}px`,
                  backgroundColor: token.colorFillQuaternary,
                  borderRadius: token.borderRadiusSM,
                  fontSize: token.fontSizeSM,
                  overflow: "auto",
                  maxHeight: "max-content",
                  display: "flex",
                  flexDirection: "column",
                  gap: token.marginXS
               }}
            >
               {hasArguments &&
                  (!isDelegation || toolCall.status !== "started") && (
                     <div
                        style={{
                           display: "flex",
                           flexDirection: "column",
                           gap: 4
                        }}
                     >
                        <Text
                           type="secondary"
                           strong
                           style={{ fontSize: token.fontSizeSM }}
                        >
                           {t("toolCall.arguments")}
                        </Text>
                        <ToolArgumentsView args={toolCall.toolArgs} />
                     </div>
                  )}

               {(hasNested ||
                  (isDelegation && toolCall.status === "started")) && (
                  <div
                     style={{
                        borderLeft: `2px solid ${token.colorBorderSecondary}`,
                        marginLeft: 2,
                        paddingLeft: token.paddingSM
                     }}
                  >
                     {hasNested ? (
                        renderNestedSegments?.({
                           nestedSegments,
                           allSegments,
                           toolCall
                        })
                     ) : (
                        <Flex align="center" gap="small">
                           <LoadingOutlined
                              spin
                              style={{ color: token.colorPrimary }}
                           />
                           <span>{t("messageSegments.working")}</span>
                        </Flex>
                     )}
                  </div>
               )}

               {!isDelegation && toolCall.result != null && (
                  <div
                     style={{
                        display: "flex",
                        flexDirection: "column",
                        gap: 4
                     }}
                  >
                     <Text
                        type="secondary"
                        strong
                        style={{ fontSize: token.fontSizeSM }}
                     >
                        {t("toolCall.result")}
                     </Text>
                     <ToolResultView
                        result={toolCall.result}
                        artifacts={artifacts}
                        onOpenArtifact={onOpenArtifact}
                     />
                  </div>
               )}

               {isDelegation &&
                  !hasNested &&
                  !failed &&
                  toolCall.result != null && (
                     <div
                        style={{
                           display: "flex",
                           flexDirection: "column",
                           gap: 4
                        }}
                     >
                        <Text
                           type="secondary"
                           strong
                           style={{ fontSize: token.fontSizeSM }}
                        >
                           {t("toolCall.result")}
                        </Text>
                        <MarkdownRenderer
                           content={String(toolCall.result)}
                           resolveImageBlob={resolveImageBlob}
                        />
                     </div>
                  )}

               {isDelegation && hasUsage && usageLabel && (
                  <Text
                     type="secondary"
                     data-testid="tool-call-usage"
                     title={usageTitle}
                     style={{ fontSize: token.fontSizeSM }}
                  >
                     {t("toolCall.tokens")}: {usageLabel}
                  </Text>
               )}

               {toolCall.toolCallError && !resultShowsFailure && (
                  <div
                     style={{
                        display: "flex",
                        flexDirection: "column",
                        gap: 4
                     }}
                  >
                     <Text
                        type="secondary"
                        strong
                        style={{ fontSize: token.fontSizeSM }}
                     >
                        {t("toolCall.error")}
                     </Text>
                     <Text type="danger" style={{ fontSize: token.fontSizeSM }}>
                        {toolCall.toolCallError}
                     </Text>
                  </div>
               )}

               {!isDelegation && toolCall.toolName && (
                  <Text
                     type="secondary"
                     style={{
                        fontSize: token.fontSizeSM,
                        fontFamily: token.fontFamilyCode,
                        opacity: 0.7
                     }}
                  >
                     {toolCall.toolName}
                  </Text>
               )}
            </div>
         )}
      </div>
   );
};

export default ToolCallDisplay;
