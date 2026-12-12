import { CodeHighlighter } from "@ant-design/x";
import {
   BarChartOutlined,
   CodeOutlined,
   DatabaseOutlined,
   FileTextOutlined,
   TableOutlined
} from "@kontext-tech/icons";
import { Button, Flex, Popover, Typography, theme } from "antd";
import React from "react";
import type { ChatObjectSegment } from "../types/chat";

const { Text } = Typography;

type ObjectKind = "sql" | "table" | "chart" | "notebook" | "image" | "unknown";

type JsonRecord = Record<string, unknown>;

const asRecord = (value: unknown): JsonRecord | null =>
   typeof value === "object" && value !== null && !Array.isArray(value)
      ? (value as JsonRecord)
      : null;

const readString = (
   record: JsonRecord,
   ...keys: string[]
): string | undefined => {
   for (const key of keys) {
      const value = record[key];
      if (typeof value === "string" && value.trim()) {
         return value;
      }
   }
   return undefined;
};

const readNumber = (
   record: JsonRecord,
   ...keys: string[]
): number | undefined => {
   for (const key of keys) {
      const value = record[key];
      if (typeof value === "number" && Number.isFinite(value)) {
         return value;
      }
   }
   return undefined;
};

const normalizeKind = (value: string | undefined): ObjectKind | null => {
   switch (value?.toLowerCase()) {
      case "sql":
      case "query":
      case "sql_result":
      case "sql_execution":
         return "sql";
      case "table":
      case "data_table":
      case "datatable":
      case "dataset":
         return "table";
      case "chart":
      case "visualization":
      case "chart_result":
      case "chart_mutation":
         return "chart";
      case "notebook":
      case "notebook_result":
         return "notebook";
      case "image":
      case "img":
      case "image_result":
         return "image";
      default:
         return null;
   }
};

const resolveKind = (data: JsonRecord): ObjectKind => {
   const explicit = normalizeKind(
      readString(data, "kind", "type", "objectType", "artifactType")
   );
   if (explicit) {
      return explicit;
   }

   // Chart payloads carry a `code` snippet too, so check chart fields first.
   if (
      readString(data, "chartType", "chartId") ||
      asRecord(data.chart) !== null
   ) {
      return "chart";
   }
   if (readString(data, "sql", "query", "code")) {
      return "sql";
   }
   if (readString(data, "notebookId") || Array.isArray(data.blocks)) {
      return "notebook";
   }
   if (readString(data, "imageUrl", "url", "src")) {
      return "image";
   }
   if (Array.isArray(data.rows) || Array.isArray(data.columns)) {
      return "table";
   }
   return "unknown";
};

const resolveArtifactId = (data: JsonRecord): string | undefined =>
   readString(
      data,
      "artifactId",
      "dataId",
      "chartId",
      "notebookId",
      "fileId",
      "id"
   );

const resolveTitle = (kind: ObjectKind, data: JsonRecord): string => {
   const explicit = readString(data, "title", "name", "label", "caption");
   if (explicit) {
      return explicit;
   }
   switch (kind) {
      case "sql":
         return "Query result";
      case "table":
         return "Data table";
      case "chart":
         return "Chart";
      case "notebook":
         return "Notebook";
      case "image":
         return "Image";
      default:
         return "Result";
   }
};

const renderKindIcon = (kind: ObjectKind) => {
   switch (kind) {
      case "sql":
         return <CodeOutlined />;
      case "table":
         return <TableOutlined />;
      case "chart":
         return <BarChartOutlined />;
      case "notebook":
         return <FileTextOutlined />;
      case "image":
         return <DatabaseOutlined />;
      default:
         return null;
   }
};

const getActionLabel = (kind: ObjectKind): string => {
   switch (kind) {
      case "table":
         return "Open data";
      case "chart":
         return "Open chart";
      case "notebook":
         return "Open notebook";
      case "image":
         return "Open image";
      default:
         return "Open result";
   }
};

export interface ObjectSegmentDisplayProps {
   segment: ChatObjectSegment;
   /** Opens an artifact in the chat artifacts panel. */
   onOpenArtifact?: (artifactId: string) => void;
}

/**
 * Renders a structured `ChatObjectSegment` (SQL, table, chart, notebook, or
 * image payload) as a first-class block instead of raw JSON. The generic
 * `data` record is read tolerantly: the payload may name its kind in
 * `kind`/`type`, or the renderer infers it from the fields it carries.
 */
const ObjectSegmentDisplay: React.FC<ObjectSegmentDisplayProps> = ({
   segment,
   onOpenArtifact
}) => {
   const { token } = theme.useToken();
   const data = segment.data ?? {};
   const kind = resolveKind(data);
   const title = resolveTitle(kind, data);
   const description = readString(data, "description", "summary", "message");
   const sql = readString(data, "sql", "query", "code");
   const language = readString(data, "language") ?? "sql";
   const artifactId = resolveArtifactId(data);
   const imageUrl = readString(data, "imageUrl", "url", "src");
   const rowCount =
      readNumber(data, "rowCount") ??
      (Array.isArray(data.rows) ? data.rows.length : undefined);

   const details: React.ReactNode[] = [];
   if (rowCount !== undefined) {
      details.push(
         `${new Intl.NumberFormat().format(rowCount)} ${
            rowCount === 1 ? "row" : "rows"
         }`
      );
   }
   if (description) {
      details.push(description);
   }

   return (
      <div
         style={{
            marginTop: token.marginXS,
            marginBottom: token.marginXS,
            border: `1px solid ${token.colorBorderSecondary}`,
            borderRadius: token.borderRadiusSM,
            background: token.colorFillQuaternary,
            padding: `${token.paddingXS}px ${token.paddingSM}px`
         }}
      >
         <Flex align="center" justify="space-between" gap={token.paddingXS}>
            <Flex align="center" gap={token.paddingXXS} style={{ minWidth: 0 }}>
               <span style={{ color: token.colorTextSecondary }}>
                  {renderKindIcon(kind)}
               </span>
               <Text strong style={{ fontSize: token.fontSizeSM }}>
                  {title}
               </Text>
               {details.length > 0 && (
                  <Text
                     type="secondary"
                     style={{ fontSize: token.fontSizeSM - 1 }}
                     title={details.join(" · ")}
                  >
                     {details.join(" · ")}
                  </Text>
               )}
            </Flex>
            <Flex align="center" gap={token.paddingXXS}>
               {sql && (
                  <Popover
                     trigger="click"
                     placement="topRight"
                     title="Query"
                     content={
                        <div
                           style={{
                              maxWidth: 560,
                              maxHeight: 320,
                              overflow: "auto"
                           }}
                        >
                           <CodeHighlighter lang={language}>
                              {sql}
                           </CodeHighlighter>
                        </div>
                     }
                  >
                     <Button size="small" type="link">
                        View query
                     </Button>
                  </Popover>
               )}
               {artifactId && onOpenArtifact && (
                  <Button
                     size="small"
                     type="link"
                     onClick={() => onOpenArtifact(artifactId)}
                  >
                     {getActionLabel(kind)}
                  </Button>
               )}
            </Flex>
         </Flex>

         {kind === "image" && imageUrl && (
            <img
               src={imageUrl}
               alt={title}
               style={{
                  display: "block",
                  maxWidth: "100%",
                  marginTop: token.marginXS,
                  borderRadius: token.borderRadiusSM
               }}
            />
         )}

         {kind === "unknown" && (
            <pre
               style={{
                  margin: `${token.marginXS}px 0 0`,
                  padding: token.paddingXS,
                  maxHeight: 200,
                  overflow: "auto",
                  fontSize: token.fontSizeSM - 1,
                  fontFamily: token.fontFamilyCode,
                  background: token.colorFillTertiary,
                  borderRadius: token.borderRadiusSM
               }}
            >
               {JSON.stringify(data, null, 2)}
            </pre>
         )}
      </div>
   );
};

export default ObjectSegmentDisplay;
