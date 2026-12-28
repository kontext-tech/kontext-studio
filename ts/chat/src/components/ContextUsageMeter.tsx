import type { ChatMessage, ChatSessionModel } from "@kontext-tech/schema";
import { Popover, Progress, Typography, theme } from "antd";
import React, { useMemo } from "react";
import {
   formatCacheHit,
   formatExactTokenCount,
   formatExactTokenPair,
   formatTokenCount,
   formatTokenPair,
   formatUsagePercent,
   summarizeSubAgentUsage
} from "../utils/tokenUsage";

const { Text } = Typography;
const { useToken } = theme;

const RING_SIZE = 18;
const RING_STROKE = 2.5;
const RING_RADIUS = (RING_SIZE - RING_STROKE) / 2;
const RING_CIRCUMFERENCE = 2 * Math.PI * RING_RADIUS;

const WARNING_PERCENT = 80;
const DANGER_PERCENT = 95;

export interface ContextUsageMeterProps {
   chatSession?: ChatSessionModel | null;
   contextWindow?: number | null;
   messages?: readonly ChatMessage[] | null;
}

interface ContextRingProps {
   percent: number;
   color: string;
   trackColor: string;
}

const ContextRing = ({ percent, color, trackColor }: ContextRingProps) => {
   const center = RING_SIZE / 2;
   const clamped = Math.min(Math.max(percent, 0), 100);
   return (
      <svg
         width={RING_SIZE}
         height={RING_SIZE}
         viewBox={`0 0 ${RING_SIZE} ${RING_SIZE}`}
         aria-hidden="true"
         style={{ display: "block", flexShrink: 0 }}
      >
         <circle
            cx={center}
            cy={center}
            r={RING_RADIUS}
            fill="none"
            stroke={trackColor}
            strokeWidth={RING_STROKE}
         />
         {clamped > 0 && (
            <circle
               cx={center}
               cy={center}
               r={RING_RADIUS}
               fill="none"
               stroke={color}
               strokeWidth={RING_STROKE}
               strokeLinecap="round"
               strokeDasharray={RING_CIRCUMFERENCE}
               strokeDashoffset={RING_CIRCUMFERENCE * (1 - clamped / 100)}
               transform={`rotate(-90 ${center} ${center})`}
            />
         )}
      </svg>
   );
};

interface DetailRowProps {
   label: string;
   value: string;
   title?: string;
   testId: string;
}

const DetailRow = ({ label, value, title, testId }: DetailRowProps) => (
   <div
      style={{
         display: "flex",
         justifyContent: "space-between",
         gap: 16,
         padding: "2px 0"
      }}
   >
      <Text type="secondary">{label}</Text>
      <Text data-testid={testId} title={title}>
         {value}
      </Text>
   </div>
);

const ContextUsageMeter: React.FC<ContextUsageMeterProps> = ({
   chatSession,
   contextWindow,
   messages
}) => {
   const { token } = useToken();
   const subAgentUsage = useMemo(
      () => summarizeSubAgentUsage(messages ?? []),
      [messages]
   );

   const sessionIn = chatSession?.tokensInbound ?? 0;
   const sessionOut = chatSession?.tokensOutbound ?? 0;
   const sessionCacheRead = chatSession?.cacheReadTokens ?? 0;
   const lastTurnCacheRead = chatSession?.lastTurnCacheReadTokens ?? 0;
   const hasSessionUsage = sessionIn > 0 || sessionOut > 0;

   const windowTokens =
      contextWindow != null && contextWindow > 0 ? contextWindow : null;
   const contextUsed = chatSession?.contextTokens ?? null;
   const percent =
      contextUsed != null && contextUsed >= 0 && windowTokens != null
         ? Math.min(100, Math.max(0, (contextUsed / windowTokens) * 100))
         : null;
   const percentLabel = percent != null ? formatUsagePercent(percent) : null;

   if (percent == null && !hasSessionUsage) {
      return null;
   }

   const color =
      percent != null && percent >= DANGER_PERCENT
         ? token.colorError
         : percent != null && percent >= WARNING_PERCENT
           ? token.colorWarning
           : token.colorPrimary;

   const lastIn = chatSession?.lastTurnTokensInbound ?? null;
   const lastOut = chatSession?.lastTurnTokensOutbound ?? null;
   const hasLastTurn = lastIn != null || lastOut != null;
   const remaining =
      percent != null && contextUsed != null && windowTokens != null
         ? Math.max(windowTokens - contextUsed, 0)
         : null;

   const triggerLabel =
      percentLabel != null
         ? percentLabel
         : formatTokenPair(sessionIn, sessionOut);

   const details = (
      <div style={{ minWidth: 240 }} data-testid="chat-context-details">
         <Text strong>Context</Text>
         {percent != null && contextUsed != null && windowTokens != null && (
            <>
               <div
                  style={{
                     display: "flex",
                     justifyContent: "space-between",
                     gap: 16,
                     marginTop: 8
                  }}
               >
                  <Text>{percentLabel} used</Text>
                  <Text
                     type="secondary"
                     title={`${formatExactTokenCount(contextUsed)} / ${formatExactTokenCount(windowTokens)} tokens`}
                  >
                     {formatTokenCount(contextUsed)} /{" "}
                     {formatTokenCount(windowTokens)}
                  </Text>
               </div>
               <Progress
                  percent={percent}
                  showInfo={false}
                  size="small"
                  strokeColor={color}
                  style={{ margin: "6px 0 2px" }}
               />
               <div style={{ marginBottom: 10 }}>
                  <Text
                     type="secondary"
                     style={{ fontSize: token.fontSizeSM }}
                     title="Includes the system prompt, tools, and conversation history"
                  >
                     Latest call (prompt + reply)
                  </Text>
               </div>
            </>
         )}
         {hasLastTurn && (
            <DetailRow
               label="Last turn"
               testId="context-last-turn"
               value={formatTokenPair(lastIn ?? 0, lastOut ?? 0)}
               title={`${formatExactTokenPair(lastIn ?? 0, lastOut ?? 0)} across coordinator model calls in the latest turn`}
            />
         )}
         <DetailRow
            label="Session total"
            testId="context-session-total"
            value={formatTokenPair(sessionIn, sessionOut)}
            title={`${formatExactTokenPair(sessionIn, sessionOut)} across all agents and model calls`}
         />
         {sessionCacheRead > 0 && (
            <DetailRow
               label="Cache hit"
               testId="context-cache-hit"
               value={formatCacheHit(sessionCacheRead, sessionIn)}
               title={`${formatExactTokenCount(sessionCacheRead)} cached input tokens across the session`}
            />
         )}
         {lastTurnCacheRead > 0 && (
            <DetailRow
               label="Last turn cache"
               testId="context-last-turn-cache"
               value={formatCacheHit(lastTurnCacheRead, lastIn ?? 0)}
               title={`${formatExactTokenCount(lastTurnCacheRead)} cached input tokens in the latest turn`}
            />
         )}
         {remaining != null && (
            <DetailRow
               label="Remaining"
               testId="context-remaining"
               value={`${formatExactTokenCount(remaining)} tokens`}
            />
         )}
         {subAgentUsage.length > 0 && (
            <div style={{ marginTop: 10 }} data-testid="context-sub-agents">
               <Text type="secondary" style={{ fontSize: token.fontSizeSM }}>
                  Sub-agents
               </Text>
               {subAgentUsage.map((summary) => (
                  <DetailRow
                     key={summary.agentName}
                     label={
                        summary.delegations > 1
                           ? `${summary.agentName} ×${summary.delegations}`
                           : summary.agentName
                     }
                     testId="context-sub-agent-usage"
                     value={`${formatTokenPair(
                        summary.inputTokens,
                        summary.outputTokens
                     )}${
                        summary.cacheReadTokens > 0
                           ? ` · ${formatCacheHit(
                                summary.cacheReadTokens,
                                summary.inputTokens
                             )} cached`
                           : ""
                     }`}
                     title={`${formatExactTokenPair(
                        summary.inputTokens,
                        summary.outputTokens
                     )}${
                        summary.cacheReadTokens > 0
                           ? ` · ${formatExactTokenCount(summary.cacheReadTokens)} cached`
                           : ""
                     } · ${summary.delegations} delegation${
                        summary.delegations === 1 ? "" : "s"
                     }, separate context per sub-agent`}
                  />
               ))}
            </div>
         )}
      </div>
   );

   return (
      <Popover
         content={details}
         trigger="hover"
         placement="bottomRight"
         mouseEnterDelay={0.05}
      >
         <button
            type="button"
            data-testid="chat-context-usage"
            aria-label={
               percentLabel != null
                  ? `Context usage ${percentLabel}`
                  : "Token usage"
            }
            style={{
               display: "inline-flex",
               alignItems: "center",
               gap: 6,
               padding: "2px 4px",
               border: "none",
               background: "transparent",
               cursor: "default",
               color: token.colorTextSecondary,
               fontSize: token.fontSizeSM,
               lineHeight: 1,
               whiteSpace: "nowrap"
            }}
         >
            {percent != null && (
               <ContextRing
                  percent={percent}
                  color={color}
                  trackColor={token.colorFillSecondary}
               />
            )}
            <span>{triggerLabel}</span>
         </button>
      </Popover>
   );
};

export default ContextUsageMeter;
