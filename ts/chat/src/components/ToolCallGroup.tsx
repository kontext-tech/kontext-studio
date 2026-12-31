import { CheckOutlined, RightOutlined } from "@kontext-tech/icons";
import { useTranslation } from "@kontext-tech/i18n";
import type { Artifact } from "@kontext-tech/schema";
import { Typography, theme } from "antd";
import React, { useState } from "react";
import type { ChatMessageSegment, ChatToolCallSegment } from "../types/chat";
import type { MarkdownImageBlobResolver } from "./MarkdownRenderer";
import ToolCallDisplay from "./ToolCallDisplay";

const { Text } = Typography;

export interface ToolCallGroupProps {
   toolCalls: ChatToolCallSegment[];
   allSegments: ChatMessageSegment[];
   resolveImageBlob?: MarkdownImageBlobResolver;
   artifacts?: readonly Artifact[];
   onOpenArtifact?: (artifactId: string) => void;
   toolCallDurations?: Record<string, number>;
}

const ToolCallGroup: React.FC<ToolCallGroupProps> = ({
   toolCalls,
   allSegments,
   resolveImageBlob,
   artifacts,
   onOpenArtifact,
   toolCallDurations
}) => {
   const { token } = theme.useToken();
   const { t } = useTranslation("chat");
   const [expanded, setExpanded] = useState(false);
   const [hovered, setHovered] = useState(false);

   return (
      <div
         style={{
            marginBottom: token.marginXS,
            marginTop: token.marginXS
         }}
      >
         <button
            type="button"
            aria-expanded={expanded}
            onClick={() => setExpanded((previous) => !previous)}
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
               backgroundColor: hovered
                  ? token.colorFillSecondary
                  : token.colorFillTertiary,
               borderRadius: token.borderRadiusSM,
               cursor: "pointer"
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
               <CheckOutlined style={{ color: token.colorSuccess }} />
               <Text strong style={{ fontSize: token.fontSize }}>
                  {t("toolCall.groupedTools", { count: toolCalls.length })}
               </Text>
            </span>
            <RightOutlined
               rotate={expanded ? 90 : 0}
               style={{
                  fontSize: "10px",
                  color: token.colorTextSecondary,
                  flexShrink: 0
               }}
            />
         </button>
         {expanded && (
            <div style={{ marginTop: 4 }}>
               {toolCalls.map((toolCall) => (
                  <ToolCallDisplay
                     key={toolCall.toolCallId ?? toolCall.cid}
                     toolCall={toolCall}
                     allSegments={allSegments}
                     resolveImageBlob={resolveImageBlob}
                     artifacts={artifacts}
                     onOpenArtifact={onOpenArtifact}
                     nested={true}
                     durationMs={
                        toolCall.toolCallId
                           ? toolCallDurations?.[toolCall.toolCallId]
                           : undefined
                     }
                  />
               ))}
            </div>
         )}
      </div>
   );
};

export default ToolCallGroup;
