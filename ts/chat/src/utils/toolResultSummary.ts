import type { ChatToolCallSegment } from "../types/chat";

/**
 * Tool results carry the structured payload the agent used (SQL execution,
 * chart, notebook, Python run). This module turns those payloads into
 * plain-language summaries so the transcript can show what an answer is built
 * on without expanding raw JSON.
 */

type JsonRecord = Record<string, unknown>;

const asRecord = (value: unknown): JsonRecord | null =>
   typeof value === "object" && value !== null && !Array.isArray(value)
      ? (value as JsonRecord)
      : null;

const asRecords = (value: unknown): JsonRecord[] =>
   Array.isArray(value)
      ? value.map(asRecord).filter((item): item is JsonRecord => item !== null)
      : [];

const read = (record: JsonRecord | null, ...keys: string[]): unknown => {
   if (!record) {
      return undefined;
   }
   for (const key of keys) {
      const value = record[key];
      if (value !== undefined && value !== null) {
         return value;
      }
   }
   return undefined;
};

const readString = (
   record: JsonRecord | null,
   ...keys: string[]
): string | undefined => {
   const value = read(record, ...keys);
   return typeof value === "string" && value.trim() ? value : undefined;
};

const readNumber = (
   record: JsonRecord | null,
   ...keys: string[]
): number | undefined => {
   const value = read(record, ...keys);
   return typeof value === "number" && Number.isFinite(value)
      ? value
      : undefined;
};

export const parseToolResult = (result: unknown): JsonRecord | null => {
   if (typeof result === "string") {
      const trimmed = result.trim();
      if (!trimmed || trimmed === "null") {
         return null;
      }
      try {
         return asRecord(JSON.parse(trimmed));
      } catch {
         return null;
      }
   }
   return asRecord(result);
};

const formatRowCount = (count: number): string =>
   `${new Intl.NumberFormat().format(count)} ${count === 1 ? "row" : "rows"}`;

const extractTableName = (sql?: string): string | undefined => {
   if (!sql) {
      return undefined;
   }
   const match =
      sql.match(/\bfrom\s+["`[]?([\w.$"]+)/i) ??
      sql.match(/\bjoin\s+["`[]?([\w.$"]+)/i);
   return match?.[1]
      ?.replace(/[`"[\]]/g, "")
      .split(".")
      .pop();
};

const CHART_TYPE_LABELS: Record<string, string> = {
   area: "area chart",
   bar: "bar chart",
   box: "box plot",
   column: "column chart",
   dualAxes: "dual-axis chart",
   funnel: "funnel chart",
   heatmap: "heatmap",
   histogram: "histogram",
   line: "line chart",
   map: "map",
   pie: "pie chart",
   radar: "radar chart",
   scatter: "scatter plot",
   stock: "stock chart"
};

const describeChart = (result: JsonRecord): string => {
   const chart = asRecord(result.chart);
   const chartType =
      readString(chart, "chartType") ?? readString(result, "chartType");
   const label = chartType ? CHART_TYPE_LABELS[chartType] : undefined;
   const name = readString(chart, "name") ?? readString(result, "name");

   if (label && name) {
      return `Built a ${label} “${name}”`;
   }
   if (label) {
      return `Built a ${label}`;
   }
   if (name) {
      return `Built the chart “${name}”`;
   }
   return "Built a chart";
};

const summarizeSqlResult = (result: JsonRecord): string => {
   const dataRef = asRecord(result.dataRef);
   const preview = asRecord(result.preview);
   const table = asRecord(read(preview, "table"));
   const rowCount =
      readNumber(preview, "rowCount") ??
      readNumber(table, "rowCount") ??
      (Array.isArray(read(table, "rows"))
         ? (read(table, "rows") as unknown[]).length
         : undefined);
   const tableName =
      readString(dataRef, "tableName") ??
      extractTableName(readString(dataRef, "code"));

   const parts = [`Queried ${tableName ?? "data"}`];
   if (rowCount !== undefined) {
      parts.push(formatRowCount(rowCount));
   }
   return parts.join(" · ");
};

/**
 * One-line description of what a completed tool call did. Returns null while
 * the call is still running or when the payload carries no usable summary, so
 * callers can keep the existing tool title alone.
 */
export const summarizeToolCall = (
   toolCall: ChatToolCallSegment
): string | null => {
   if (toolCall.status === "error" || toolCall.toolCallError) {
      return toolCall.toolCallError
         ? `Failed: ${toolCall.toolCallError}`
         : "Failed";
   }

   const result = parseToolResult(toolCall.result);
   if (!result) {
      return null;
   }

   if (result.success === false) {
      const message =
         readString(result, "error") ?? readString(result, "message");
      return message ? `Failed: ${message}` : "Failed";
   }

   switch (readString(result, "type")) {
      case "sql_execution":
         return summarizeSqlResult(result);
      case "sql_execution_batch": {
         const count =
            readNumber(result, "resultsCount") ??
            asRecords(read(result, "results")).length;
         return `Ran ${count} ${count === 1 ? "query" : "queries"}`;
      }
      case "sql_validation":
         return "Checked SQL";
      case "python_execution":
         return "Ran Python code";
      case "python_validation":
         return "Checked Python code";
      case "chart_mutation":
         return describeChart(result);
      case "chart_batch": {
         const count =
            readNumber(result, "chartsCount") ??
            asRecords(read(result, "charts")).length;
         return `Built ${count} ${count === 1 ? "chart" : "charts"}`;
      }
      case "notebook_mutation":
      case "notebook_info": {
         const name = readString(result, "name");
         return name ? `Opened notebook “${name}”` : "Opened a notebook";
      }
      case "notebook_block_mutation":
         return "Edited a notebook block";
      case "notebook_multi_block_mutation":
         return "Edited notebook blocks";
      case "catalog_search": {
         const count = asRecords(read(result, "tables")).length;
         return `Found ${count} ${count === 1 ? "table" : "tables"}`;
      }
      case "knowledge_search": {
         const count = asRecords(read(result, "concepts")).length;
         return `Found ${count} ${count === 1 ? "definition" : "definitions"}`;
      }
      default: {
         const message = readString(result, "message");
         return message && message.length <= 120 ? message : null;
      }
   }
};
