import { CodeHighlighter } from "@ant-design/x";
import { translate, useTranslation } from "@kontext-tech/i18n";
import { RightOutlined } from "@kontext-tech/icons";
import type { Artifact } from "@kontext-tech/schema";
import { ArtifactType } from "@kontext-tech/schema";
import { Alert, Button, theme, Typography } from "antd";
import React, { useMemo, useState } from "react";
import ArtifactTypeIcon, { getArtifactTypeLabelKey } from "./ArtifactTypeIcon";
import {
   asRecord,
   asRecords,
   collectToolResultArtifacts,
   parseToolResultRecord,
   read,
   readNumber,
   readString,
   type JsonRecord,
   type ToolArtifactLink
} from "../utils/toolResult";
import { formatRowCount } from "../utils/toolResultSummary";

export interface ToolResultViewProps {
   result: unknown;
   artifacts?: readonly Artifact[];
   onOpenArtifact?: (artifactId: string) => void;
}

const { Text } = Typography;

const MAX_LIST_ITEMS = 8;
const MAX_TABLE_ROWS = 8;

const formatCellValue = (value: unknown): string => {
   if (value === null || value === undefined) {
      return "null";
   }
   return typeof value === "object" ? JSON.stringify(value) : String(value);
};

interface ArtifactChipsProps {
   links: ToolArtifactLink[];
   artifacts?: readonly Artifact[];
   onOpenArtifact?: (artifactId: string) => void;
}

const ArtifactChips: React.FC<ArtifactChipsProps> = ({
   links,
   artifacts,
   onOpenArtifact
}) => {
   const { token } = theme.useToken();
   const { t } = useTranslation("chat");
   const artifactById = useMemo(() => {
      const map = new Map<string, Artifact>();
      for (const artifact of artifacts ?? []) {
         map.set(artifact.artifactId, artifact);
      }
      return map;
   }, [artifacts]);
   // Only session artifacts get chips; hidden working tables stay out of the
   // artifact surface (their preview is still rendered in the tool result).
   const visibleLinks = useMemo(
      () =>
         artifacts
            ? links.filter((link) => artifactById.has(link.artifactId))
            : links,
      [links, artifacts, artifactById]
   );

   if (visibleLinks.length === 0) {
      return null;
   }

   return (
      <div
         style={{
            display: "flex",
            flexWrap: "wrap",
            gap: token.marginXXS
         }}
      >
         {visibleLinks.map((link) => {
            const artifact = artifactById.get(link.artifactId);
            const type = (artifact?.artifactType ??
               link.artifactType) as ArtifactType;
            const title =
               artifact?.title ||
               link.title ||
               t(getArtifactTypeLabelKey(type));
            const clickable = Boolean(
               onOpenArtifact && (!artifacts || artifact)
            );
            const chipStyle: React.CSSProperties = {
               display: "inline-flex",
               alignItems: "center",
               gap: 6,
               padding: "2px 8px",
               borderRadius: token.borderRadiusSM,
               border: `1px solid ${token.colorBorderSecondary}`,
               backgroundColor: token.colorBgContainer,
               color: token.colorText,
               fontSize: token.fontSizeSM,
               lineHeight: "20px"
            };
            const label = (
               <>
                  <ArtifactTypeIcon type={type} />
                  <span
                     style={{
                        overflow: "hidden",
                        textOverflow: "ellipsis",
                        whiteSpace: "nowrap",
                        maxWidth: 240
                     }}
                  >
                     {title}
                  </span>
               </>
            );

            return clickable ? (
               <button
                  key={link.artifactId}
                  type="button"
                  onClick={() => onOpenArtifact?.(link.artifactId)}
                  style={{ ...chipStyle, cursor: "pointer" }}
                  title={title}
               >
                  {label}
               </button>
            ) : (
               <span key={link.artifactId} style={chipStyle}>
                  {label}
               </span>
            );
         })}
      </div>
   );
};

const ResultTableView: React.FC<{ table: JsonRecord }> = ({ table }) => {
   const { token } = theme.useToken();
   const columns = asRecords(table.columns);
   const rows = Array.isArray(table.rows) ? (table.rows as unknown[]) : [];

   if (rows.length === 0) {
      return null;
   }

   const arrayRows = rows.map((row) =>
      Array.isArray(row) ? (row as unknown[]) : null
   );
   const firstArrayRow = arrayRows.find(
      (row): row is unknown[] => row !== null
   );
   const firstObjectRow = rows
      .map(asRecord)
      .find((row): row is JsonRecord => row !== null);
   const headers =
      columns.length > 0
         ? columns.map((column) => String(column.name ?? ""))
         : firstArrayRow
           ? firstArrayRow.map((_value, index) => String(index + 1))
           : firstObjectRow
             ? Object.keys(firstObjectRow)
             : [];
   const rowsAsArrays = rows.map(
      (row, index) =>
         arrayRows[index] ?? headers.map((header) => asRecord(row)?.[header])
   );
   const visibleRows = rowsAsArrays.slice(0, MAX_TABLE_ROWS);

   return (
      <div style={{ overflowX: "auto" }}>
         <table
            style={{
               borderCollapse: "collapse",
               fontSize: token.fontSizeSM,
               width: "100%"
            }}
         >
            <thead>
               <tr>
                  {headers.map((header, index) => (
                     <th
                        key={`${header}-${index}`}
                        style={{
                           padding: "4px 8px",
                           textAlign: "left",
                           fontWeight: 600,
                           backgroundColor: token.colorFillSecondary,
                           border: `1px solid ${token.colorBorderSecondary}`,
                           whiteSpace: "nowrap"
                        }}
                     >
                        {header}
                     </th>
                  ))}
               </tr>
            </thead>
            <tbody>
               {visibleRows.map((row, rowIndex) => (
                  <tr key={rowIndex}>
                     {headers.map((_header, columnIndex) => (
                        <td
                           key={columnIndex}
                           style={{
                              padding: "4px 8px",
                              border: `1px solid ${token.colorBorderSecondary}`,
                              whiteSpace: "nowrap"
                           }}
                        >
                           {formatCellValue(row[columnIndex])}
                        </td>
                     ))}
                  </tr>
               ))}
            </tbody>
         </table>
         {rows.length > visibleRows.length && (
            <Text
               type="secondary"
               style={{
                  fontSize: token.fontSizeSM,
                  display: "block",
                  marginTop: 4
               }}
            >
               {translate("chat", "toolCall.moreRows", {
                  count: rows.length - visibleRows.length
               })}
            </Text>
         )}
      </div>
   );
};

const PythonOutputsView: React.FC<{ outputs: JsonRecord[] }> = ({
   outputs
}) => {
   const { token } = theme.useToken();
   const { t } = useTranslation("chat");

   if (outputs.length === 0) {
      return null;
   }

   const preStyle: React.CSSProperties = {
      margin: 0,
      padding: "6px 8px",
      whiteSpace: "pre-wrap",
      wordBreak: "break-word",
      backgroundColor: token.colorFillQuaternary,
      borderRadius: token.borderRadiusSM,
      fontFamily: token.fontFamilyCode,
      fontSize: token.fontSizeSM,
      lineHeight: 1.5
   };
   const imgStyle: React.CSSProperties = {
      maxWidth: "100%",
      height: "auto",
      borderRadius: token.borderRadiusSM,
      border: `1px solid ${token.colorBorderSecondary}`
   };

   return (
      <div
         style={{
            display: "flex",
            flexDirection: "column",
            gap: token.marginXS
         }}
      >
         {outputs.map((output, index) => {
            const type = readString(output, "type");
            const content =
               typeof output.content === "string" ? output.content : "";
            const name = readString(output, "name");
            const alt = name || t("toolCall.pythonOutputImage");

            if (type === "text") {
               return (
                  <pre key={index} style={preStyle}>
                     {content}
                  </pre>
               );
            }
            if (type === "json") {
               let formatted: string;
               try {
                  formatted = JSON.stringify(JSON.parse(content), null, 2);
               } catch {
                  formatted = content;
               }
               return (
                  <CodeHighlighter
                     key={index}
                     lang="json"
                     highlightProps={{ wrapLines: true }}
                  >
                     {formatted}
                  </CodeHighlighter>
               );
            }
            if (type === "image") {
               const mimeType = readString(output, "mimeType") || "image/png";
               return (
                  <img
                     key={index}
                     src={`data:${mimeType};base64,${content}`}
                     alt={alt}
                     style={imgStyle}
                  />
               );
            }
            if (type === "image_ref") {
               const imageUrl = readString(output, "imageUrl");
               if (imageUrl) {
                  return (
                     <img
                        key={index}
                        src={imageUrl}
                        alt={alt}
                        style={imgStyle}
                     />
                  );
               }
               return (
                  <Text
                     key={index}
                     type="secondary"
                     style={{ fontSize: token.fontSizeSM }}
                  >
                     {alt}
                  </Text>
               );
            }
            if (type === "resource") {
               const uri = readString(output, "uri") ?? "";
               return (
                  <Text
                     key={index}
                     type="secondary"
                     style={{
                        fontSize: token.fontSizeSM,
                        fontFamily: token.fontFamilyCode,
                        wordBreak: "break-all"
                     }}
                  >
                     {name ? `${name} · ${uri}` : uri}
                  </Text>
               );
            }
            return (
               <pre key={index} style={preStyle}>
                  {content || JSON.stringify(output, null, 2)}
               </pre>
            );
         })}
      </div>
   );
};

const SimpleList: React.FC<{ items: string[] }> = ({ items }) => {
   const { token } = theme.useToken();
   const visible = items.slice(0, MAX_LIST_ITEMS);
   if (items.length === 0) {
      return null;
   }
   return (
      <div style={{ display: "flex", flexDirection: "column", gap: 2 }}>
         {visible.map((item, index) => (
            <Text
               key={`${item}-${index}`}
               style={{ fontSize: token.fontSizeSM, wordBreak: "break-word" }}
            >
               {item}
            </Text>
         ))}
         {items.length > visible.length && (
            <Text type="secondary" style={{ fontSize: token.fontSizeSM }}>
               {translate("chat", "toolCall.moreItems", {
                  count: items.length - visible.length
               })}
            </Text>
         )}
      </div>
   );
};

const getSqlTableInfo = (record: JsonRecord) => {
   const preview = asRecord(record.preview);
   const table = asRecord(read(preview, "table"));
   const rows = Array.isArray(read(table, "rows"))
      ? (read(table, "rows") as unknown[])
      : [];
   const dataRef = asRecord(record.dataRef);
   const rowCount =
      readNumber(preview, "rowCount") ??
      readNumber(table, "rowCount") ??
      (rows.length > 0 ? rows.length : undefined);
   return {
      table: rows.length > 0 ? table : null,
      rows,
      rowCount,
      tableName:
         readString(dataRef, "tableName") ?? readString(preview, "title")
   };
};

const getTableLabels = (records: JsonRecord[]): string[] =>
   records
      .map((record) => {
         const schemaName = readString(record, "schemaName");
         const tableName = readString(record, "tableName");
         if (!tableName) {
            return "";
         }
         return schemaName ? `${schemaName}.${tableName}` : tableName;
      })
      .filter(Boolean);

const getConceptLabels = (records: JsonRecord[]): string[] =>
   records
      .map(
         (record) =>
            readString(record, "title") ??
            readString(record, "id") ??
            readString(record, "type") ??
            ""
      )
      .filter(Boolean);

const getChartItemLabel = (record: JsonRecord): string => {
   const chart = asRecord(record.chart);
   const name = readString(chart, "name") ?? readString(record, "name");
   const chartType =
      readString(chart, "chartType") ?? readString(record, "chartType");
   if (name && chartType) {
      return `${name} (${chartType})`;
   }
   return (
      name ??
      chartType ??
      readString(record, "message") ??
      translate("chat", "toolSummary.builtChartGeneric")
   );
};

const ToolResultView: React.FC<ToolResultViewProps> = ({
   result,
   artifacts,
   onOpenArtifact
}) => {
   const { token } = theme.useToken();
   const { t } = useTranslation("chat");
   const [showRaw, setShowRaw] = useState(false);

   const record = useMemo(() => parseToolResultRecord(result), [result]);
   const artifactLinks = useMemo(
      () => collectToolResultArtifacts(result),
      [result]
   );
   const rawText = useMemo(() => {
      if (typeof result === "string") {
         return record ? JSON.stringify(record, null, 2) : result;
      }
      try {
         return JSON.stringify(result, null, 2) ?? String(result);
      } catch {
         return String(result);
      }
   }, [record, result]);

   if (result === null || result === undefined) {
      return null;
   }

   if (!record) {
      return typeof result === "string" && result.trim() ? (
         <div
            style={{
               whiteSpace: "pre-wrap",
               wordBreak: "break-word",
               fontSize: token.fontSizeSM,
               lineHeight: 1.5
            }}
         >
            {result}
         </div>
      ) : null;
   }

   const failed = record.success === false;
   const message = readString(record, "message");
   let body: React.ReactNode = null;

   if (!failed) {
      switch (readString(record, "type")) {
         case "sql_execution": {
            const { table, rowCount } = getSqlTableInfo(record);
            body = table ? (
               <ResultTableView table={table} />
            ) : (
               <Text type="secondary" style={{ fontSize: token.fontSizeSM }}>
                  {[
                     message,
                     rowCount !== undefined ? formatRowCount(rowCount) : null
                  ]
                     .filter(Boolean)
                     .join(" · ")}
               </Text>
            );
            break;
         }
         case "sql_execution_batch":
            body = (
               <SimpleList
                  items={asRecords(record.results).map((item) => {
                     const { tableName, rowCount } = getSqlTableInfo(item);
                     return [
                        tableName ??
                           translate("chat", "toolSummary.dataFallback"),
                        rowCount !== undefined ? formatRowCount(rowCount) : null
                     ]
                        .filter(Boolean)
                        .join(" · ");
                  })}
               />
            );
            break;
         case "python_execution":
            body = <PythonOutputsView outputs={asRecords(record.outputs)} />;
            break;
         case "python_validation": {
            const issues = Array.isArray(record.issues)
               ? (record.issues as unknown[]).map(String)
               : [];
            body =
               issues.length > 0 ? (
                  <SimpleList items={issues} />
               ) : message ? (
                  <Text style={{ fontSize: token.fontSizeSM }}>{message}</Text>
               ) : null;
            break;
         }
         case "chart_mutation":
            body = (
               <Text style={{ fontSize: token.fontSizeSM }}>
                  {getChartItemLabel(record)}
               </Text>
            );
            break;
         case "notebook_info":
         case "notebook_mutation":
         case "notebook_block_mutation":
         case "notebook_multi_block_mutation":
         case "notebook_block_list":
         case "notebook_data_list": {
            const notebook = asRecord(record.notebook);
            const name =
               readString(record, "name") ??
               readString(notebook, "title") ??
               message;
            body = name ? (
               <Text style={{ fontSize: token.fontSizeSM }}>{name}</Text>
            ) : null;
            break;
         }
         case "catalog_search":
            body = (
               <SimpleList items={getTableLabels(asRecords(record.tables))} />
            );
            break;
         case "knowledge_search":
            body = (
               <SimpleList
                  items={getConceptLabels(asRecords(record.concepts))}
               />
            );
            break;
         case "discovery":
            body = (
               <SimpleList
                  items={[
                     ...getTableLabels(asRecords(record.tables)),
                     ...getConceptLabels(asRecords(record.concepts)),
                     ...asRecords(record.documents)
                        .map((item) => readString(item, "source") ?? "")
                        .filter(Boolean)
                  ]}
               />
            );
            break;
         default: {
            const { table } = getSqlTableInfo(record);
            body = table ? (
               <ResultTableView table={table} />
            ) : message ? (
               <Text style={{ fontSize: token.fontSizeSM }}>{message}</Text>
            ) : null;
         }
      }
   }

   return (
      <div
         style={{
            display: "flex",
            flexDirection: "column",
            gap: token.marginXS
         }}
      >
         {failed ? (
            <Alert
               type="error"
               showIcon
               message={
                  readString(record, "error") ??
                  message ??
                  t("toolSummary.failed")
               }
            />
         ) : (
            body
         )}
         <ArtifactChips
            links={artifactLinks}
            artifacts={artifacts}
            onOpenArtifact={onOpenArtifact}
         />
         <Button
            type="text"
            size="small"
            icon={
               <RightOutlined
                  rotate={showRaw ? 90 : 0}
                  style={{ fontSize: "10px" }}
               />
            }
            onClick={() => setShowRaw((previous) => !previous)}
            style={{
               alignSelf: "flex-start",
               height: "20px",
               padding: "0 4px",
               color: token.colorTextSecondary,
               fontSize: token.fontSizeSM
            }}
         >
            {t("toolCall.rawJson")}
         </Button>
         {showRaw && (
            <CodeHighlighter lang="json" highlightProps={{ wrapLines: true }}>
               {rawText}
            </CodeHighlighter>
         )}
      </div>
   );
};

export default ToolResultView;
