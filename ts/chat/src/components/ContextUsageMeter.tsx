import { Popover, Progress, Typography, theme } from "antd";
import React from "react";
import {
   formatExactTokenCount,
   formatTokenCount,
   formatUsagePercent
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
   sessionTokensInbound?: number | null;
   sessionTokensOutbound?: number | null;
   lastTurnTokensInbound?: number | null;
   lastTurnTokensOutbound?: number | null;
   contextTokens?: number | null;
   contextWindow?: number | null;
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
   sessionTokensInbound,
   sessionTokensOutbound,
   lastTurnTokensInbound,
   lastTurnTokensOutbound,
   contextTokens,
   contextWindow
}) => {
   const { token } = useToken();

   const sessionIn = sessionTokensInbound ?? 0;
   const sessionOut = sessionTokensOutbound ?? 0;
   const hasSessionUsage = sessionIn > 0 || sessionOut > 0;

   const hasContextWindow = contextWindow != null && contextWindow > 0;
   const contextUsed = contextTokens ?? null;
   const percent =
      contextUsed != null && contextUsed >= 0 && hasContextWindow
         ? Math.min(
              100,
              Math.max(0, (contextUsed / (contextWindow as number)) * 100)
           )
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

   const hasLastTurn =
      lastTurnTokensInbound != null || lastTurnTokensOutbound != null;
   const lastIn = lastTurnTokensInbound ?? 0;
   const lastOut = lastTurnTokensOutbound ?? 0;
   // A turn can make several model calls (team delegation, tool loops); the
   // context meter only tracks the final call, so say so when they differ.
   const lastTurnSpansCalls =
      contextUsed != null && hasLastTurn && lastIn + lastOut > contextUsed;
   const remaining =
      percent != null && contextUsed != null && hasContextWindow
         ? Math.max((contextWindow as number) - contextUsed, 0)
         : null;

   const triggerLabel =
      percentLabel != null
         ? percentLabel
         : `${formatTokenCount(sessionIn)} in · ${formatTokenCount(sessionOut)} out`;

   const details = (
      <div style={{ minWidth: 240 }} data-testid="chat-context-details">
         <Text strong>Context</Text>
         {percent != null && contextUsed != null && hasContextWindow && (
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
                     title={`${formatExactTokenCount(contextUsed)} / ${formatExactTokenCount(contextWindow as number)} tokens`}
                  >
                     {formatTokenCount(contextUsed)} /{" "}
                     {formatTokenCount(contextWindow as number)}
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
                  <Text type="secondary" style={{ fontSize: token.fontSizeSM }}>
                     Latest model call (prompt + reply)
                  </Text>
               </div>
            </>
         )}
         {hasLastTurn && (
            <DetailRow
               label={
                  lastTurnSpansCalls ? "Last turn (all calls)" : "Last turn"
               }
               testId="context-last-turn"
               value={`${formatTokenCount(lastIn)} in · ${formatTokenCount(lastOut)} out`}
               title={
                  lastTurnSpansCalls
                     ? `${formatExactTokenCount(lastIn)} in · ${formatExactTokenCount(lastOut)} out across every model call in the latest turn`
                     : `${formatExactTokenCount(lastIn)} in · ${formatExactTokenCount(lastOut)} out`
               }
            />
         )}
         <DetailRow
            label="Session total"
            testId="context-session-total"
            value={`${formatTokenCount(sessionIn)} in · ${formatTokenCount(sessionOut)} out`}
            title={`${formatExactTokenCount(sessionIn)} in · ${formatExactTokenCount(sessionOut)} out across every agent and model call in this session`}
         />
         {remaining != null && (
            <DetailRow
               label="Remaining"
               testId="context-remaining"
               value={`${formatExactTokenCount(remaining)} tokens`}
            />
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
