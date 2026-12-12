import { CodeHighlighter } from "@ant-design/x";
import {
   BarChartOutlined,
   CodeOutlined,
   FileTextOutlined,
   TableOutlined
} from "@kontext-tech/icons";
import { Button, Flex, Popover, Typography, theme } from "antd";
import React from "react";
import type { EvidenceItem, EvidenceKind } from "../utils/toolResultEvidence";

const { Text } = Typography;

export interface EvidenceStripProps {
   items: EvidenceItem[];
   /** Ids of the artifacts currently loaded in the session. */
   availableArtifactIds?: ReadonlySet<string>;
   /** Opens an artifact in the chat artifacts panel. */
   onOpenArtifact?: (artifactId: string) => void;
}

const renderKindIcon = (kind: EvidenceKind) => {
   switch (kind) {
      case "sql":
         return <CodeOutlined />;
      case "table":
         return <TableOutlined />;
      case "chart":
         return <BarChartOutlined />;
      case "notebook":
         return <FileTextOutlined />;
      default:
         return null;
   }
};

/**
 * Compact "Evidence" row under an answer: the SQL, source tables, charts, and
 * notebooks the agent used. Only artifacts already loaded in the session are
 * clickable, so a strip never points at a panel entry that does not exist.
 */
const EvidenceStrip: React.FC<EvidenceStripProps> = ({
   items,
   availableArtifactIds,
   onOpenArtifact
}) => {
   const { token } = theme.useToken();

   if (items.length === 0) {
      return null;
   }

   return (
      <Flex
         role="group"
         aria-label="Evidence"
         align="center"
         gap={token.paddingXXS}
         wrap
         style={{ marginTop: token.marginXS }}
      >
         <Text
            type="secondary"
            style={{
               fontSize: token.fontSizeSM - 1,
               textTransform: "uppercase",
               letterSpacing: 0.4,
               marginRight: token.marginXXS
            }}
         >
            Evidence
         </Text>
         {items.map((item) => {
            const isAvailable =
               item.artifactId !== undefined &&
               item.artifactId !== "" &&
               Boolean(onOpenArtifact) &&
               (availableArtifactIds === undefined ||
                  availableArtifactIds.has(item.artifactId));
            const content = (
               <span
                  style={{
                     display: "inline-flex",
                     alignItems: "center",
                     gap: 6,
                     maxWidth: 320
                  }}
               >
                  {renderKindIcon(item.kind)}
                  <span
                     title={item.label}
                     style={{
                        overflow: "hidden",
                        textOverflow: "ellipsis",
                        whiteSpace: "nowrap"
                     }}
                  >
                     {item.label}
                  </span>
                  {item.detail && (
                     <Text
                        type="secondary"
                        style={{ fontSize: token.fontSizeSM - 1 }}
                     >
                        {item.detail}
                     </Text>
                  )}
               </span>
            );

            if (item.kind === "sql" && item.sql) {
               return (
                  <Popover
                     key={item.key}
                     trigger="click"
                     placement="topLeft"
                     title="SQL used for this answer"
                     content={
                        <div
                           style={{
                              maxWidth: 560,
                              maxHeight: 320,
                              overflow: "auto"
                           }}
                        >
                           <CodeHighlighter lang={item.language ?? "sql"}>
                              {item.sql}
                           </CodeHighlighter>
                        </div>
                     }
                  >
                     <Button size="small" type="text">
                        {content}
                     </Button>
                  </Popover>
               );
            }

            return (
               <Button
                  key={item.key}
                  size="small"
                  type="text"
                  disabled={!isAvailable}
                  title={
                     isAvailable
                        ? `Open ${item.label}`
                        : `${item.label} is no longer available`
                  }
                  onClick={() => {
                     if (isAvailable && item.artifactId) {
                        onOpenArtifact?.(item.artifactId);
                     }
                  }}
               >
                  {content}
               </Button>
            );
         })}
      </Flex>
   );
};

export default EvidenceStrip;
