import { formatNumber, translate } from "@kontext-tech/i18n";
import type { ChatToolCallSegment } from "../types/chat";
import {
   asRecord,
   asRecords,
   parseToolResultRecord,
   read,
   readNumber,
   readString,
   type JsonRecord
} from "./toolResult";

/**
 * Tool results carry the structured payload the agent used (SQL execution,
 * chart, notebook, Python run). This module turns those payloads into
 * plain-language summaries so the transcript can show what an answer is built
 * on without expanding raw JSON.
 */

export const formatRowCount = (count: number): string =>
   translate("chat", "toolSummary.rowCount", {
      count,
      formatted: formatNumber(count)
   });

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

const CHART_TYPE_KEYS: Record<string, string> = {
   area: "area",
   bar: "bar",
   box: "box",
   column: "column",
   dualAxes: "dualAxes",
   funnel: "funnel",
   heatmap: "heatmap",
   histogram: "histogram",
   line: "line",
   map: "map",
   pie: "pie",
   radar: "radar",
   scatter: "scatter"
};

const describeChart = (result: JsonRecord): string => {
   const chart = asRecord(result.chart);
   const chartType =
      readString(chart, "chartType") ?? readString(result, "chartType");
   const chartTypeKey = chartType ? CHART_TYPE_KEYS[chartType] : undefined;
   const label = chartTypeKey
      ? translate("chat", `toolSummary.chartTypes.${chartTypeKey}`)
      : undefined;
   const name = readString(chart, "name") ?? readString(result, "name");

   if (label && name) {
      return translate("chat", "toolSummary.builtChartNamed", {
         chartType: label,
         name
      });
   }
   if (label) {
      return translate("chat", "toolSummary.builtChart", {
         chartType: label
      });
   }
   if (name) {
      return translate("chat", "toolSummary.builtNamedChart", { name });
   }
   return translate("chat", "toolSummary.builtChartGeneric");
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

   const parts = [
      translate("chat", "toolSummary.queried", {
         table: tableName ?? translate("chat", "toolSummary.dataFallback")
      })
   ];
   if (rowCount !== undefined) {
      parts.push(formatRowCount(rowCount));
   }
   return parts.join(" · ");
};

const describeFailure = (detail?: string | null): string =>
   detail
      ? translate("chat", "toolSummary.failedWithDetail", { detail })
      : translate("chat", "toolSummary.failed");

/**
 * One-line description of what a completed tool call did. Returns null while
 * the call is still running or when the payload carries no usable summary, so
 * callers can keep the existing tool title alone.
 */
export const summarizeToolCall = (
   toolCall: ChatToolCallSegment
): string | null => {
   if (toolCall.status === "error" || toolCall.toolCallError) {
      return describeFailure(toolCall.toolCallError);
   }

   const result = parseToolResultRecord(toolCall.result);
   if (!result) {
      return null;
   }

   if (result.success === false) {
      const message =
         readString(result, "error") ?? readString(result, "message");
      return describeFailure(message);
   }

   switch (readString(result, "type")) {
      case "sql_execution":
         return summarizeSqlResult(result);
      case "sql_execution_batch": {
         const count =
            readNumber(result, "resultsCount") ??
            asRecords(read(result, "results")).length;
         return translate("chat", "toolSummary.ranQueries", { count });
      }
      case "sql_validation":
         return translate("chat", "toolSummary.checkedSql");
      case "python_execution":
         return translate("chat", "toolSummary.ranPython");
      case "python_validation":
         return translate("chat", "toolSummary.checkedPython");
      case "chart_mutation":
         return describeChart(result);
      case "chart_batch": {
         const count =
            readNumber(result, "chartsCount") ??
            asRecords(read(result, "charts")).length;
         return translate("chat", "toolSummary.builtCharts", { count });
      }
      case "notebook_mutation":
      case "notebook_info": {
         const name = readString(result, "name");
         return name
            ? translate("chat", "toolSummary.openedNotebookNamed", { name })
            : translate("chat", "toolSummary.openedNotebook");
      }
      case "notebook_block_mutation":
         return translate("chat", "toolSummary.editedNotebookBlock");
      case "notebook_multi_block_mutation":
         return translate("chat", "toolSummary.editedNotebookBlocks");
      case "catalog_search": {
         const count = asRecords(read(result, "tables")).length;
         return translate("chat", "toolSummary.foundTables", { count });
      }
      case "knowledge_search": {
         const count = asRecords(read(result, "concepts")).length;
         return translate("chat", "toolSummary.foundDefinitions", { count });
      }
      default: {
         const message = readString(result, "message");
         return message && message.length <= 120 ? message : null;
      }
   }
};
