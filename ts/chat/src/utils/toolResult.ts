import { ArtifactType } from "@kontext-tech/schema";
import type { ChatToolCallSegment } from "../types/chat";

export type JsonRecord = Record<string, unknown>;

export const asRecord = (value: unknown): JsonRecord | null =>
   typeof value === "object" && value !== null && !Array.isArray(value)
      ? (value as JsonRecord)
      : null;

export const asRecords = (value: unknown): JsonRecord[] =>
   Array.isArray(value)
      ? value.map(asRecord).filter((item): item is JsonRecord => item !== null)
      : [];

export const read = (record: JsonRecord | null, ...keys: string[]): unknown => {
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

export const readString = (
   record: JsonRecord | null,
   ...keys: string[]
): string | undefined => {
   const value = read(record, ...keys);
   return typeof value === "string" && value.trim() ? value : undefined;
};

export const readNumber = (
   record: JsonRecord | null,
   ...keys: string[]
): number | undefined => {
   const value = read(record, ...keys);
   return typeof value === "number" && Number.isFinite(value)
      ? value
      : undefined;
};

export const parseToolResultRecord = (result: unknown): JsonRecord | null => {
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

export const parseToolArguments = (args: unknown): JsonRecord | null => {
   if (typeof args === "string") {
      try {
         return asRecord(JSON.parse(args));
      } catch {
         return null;
      }
   }
   return asRecord(args);
};

// Tool routing identifiers are internal plumbing, not user-facing arguments.
const INTERNAL_ARGUMENT_KEY_PATTERN = /(^|_)id$/i;
const INTERNAL_ARGUMENT_KEYS = new Set(["runtime", "transfer"]);

export const isInternalToolArgumentKey = (key: string): boolean =>
   INTERNAL_ARGUMENT_KEY_PATTERN.test(key) || INTERNAL_ARGUMENT_KEYS.has(key);

export const hasToolArguments = (args: unknown): boolean => {
   const parsed = parseToolArguments(args);
   return (
      parsed !== null &&
      Object.keys(parsed).some((key) => !isInternalToolArgumentKey(key))
   );
};

export type ToolCallVisualStatus = "running" | "success" | "failed";

export const getToolCallVisualStatus = (
   toolCall: Pick<ChatToolCallSegment, "status" | "toolCallError" | "result">
): ToolCallVisualStatus => {
   if (toolCall.status === "error" || toolCall.toolCallError) {
      return "failed";
   }
   if (toolCall.status === "started") {
      return "running";
   }
   const result = parseToolResultRecord(toolCall.result);
   return result?.success === false ? "failed" : "success";
};

export interface ToolArtifactLink {
   artifactId: string;
   artifactType: ArtifactType;
   title?: string;
}

const describeChartResult = (record: JsonRecord): ToolArtifactLink[] => {
   const links: ToolArtifactLink[] = [];
   const chart = asRecord(record.chart);
   const chartId = readString(record, "chartId");
   if (chartId) {
      links.push({
         artifactId: chartId,
         artifactType: ArtifactType.Chart,
         title: readString(chart, "name") ?? readString(record, "name")
      });
   }
   const dataId = readString(record, "dataId");
   if (dataId) {
      links.push({ artifactId: dataId, artifactType: ArtifactType.DataTable });
   }
   return links;
};

const describeNotebookResult = (record: JsonRecord): ToolArtifactLink[] => {
   const notebook = asRecord(record.notebook);
   const notebookId = readString(record, "notebookId");
   if (!notebookId) {
      return [];
   }
   return [
      {
         artifactId: notebookId,
         artifactType: ArtifactType.Notebook,
         title:
            readString(record, "name") ??
            readString(notebook, "title") ??
            readString(record, "title")
      }
   ];
};

const describePythonResult = (record: JsonRecord): ToolArtifactLink[] => {
   const links: ToolArtifactLink[] = [];
   for (const savedTable of asRecords(record.savedTables)) {
      const dataTableId = readString(savedTable, "dataTableId");
      if (dataTableId) {
         links.push({
            artifactId: dataTableId,
            artifactType: ArtifactType.DataTable,
            title: readString(savedTable, "title")
         });
      }
   }
   for (const action of asRecords(record.actions)) {
      if (readString(action, "actionType") !== "openDataTable") {
         continue;
      }
      const payload = asRecord(action.payload);
      const dataId = readString(payload, "dataId");
      if (dataId) {
         links.push({
            artifactId: dataId,
            artifactType: ArtifactType.DataTable,
            title: readString(payload, "title")
         });
      }
   }
   return links;
};

const describeSqlResult = (record: JsonRecord): ToolArtifactLink[] => {
   const dataRef = asRecord(record.dataRef);
   const preview = asRecord(record.preview);
   const dataId = readString(dataRef, "dataId");
   if (!dataId) {
      return [];
   }
   return [
      {
         artifactId: dataId,
         artifactType: ArtifactType.DataTable,
         title: readString(dataRef, "tableName") ?? readString(preview, "title")
      }
   ];
};

const collectFromRecord = (
   record: JsonRecord,
   links: ToolArtifactLink[]
): void => {
   const add = (candidates: ToolArtifactLink[]): void => {
      for (const candidate of candidates) {
         const existing = links.find(
            (link) => link.artifactId === candidate.artifactId
         );
         if (!existing) {
            links.push(candidate);
         } else if (!existing.title && candidate.title) {
            existing.title = candidate.title;
         }
      }
   };

   switch (readString(record, "type")) {
      case "sql_execution":
         add(describeSqlResult(record));
         break;
      case "sql_execution_batch":
         for (const item of asRecords(record.results)) {
            collectFromRecord(item, links);
         }
         break;
      case "python_execution":
         add(describePythonResult(record));
         break;
      case "chart_mutation":
         add(describeChartResult(record));
         break;
      case "chart_batch":
         for (const item of asRecords(record.charts)) {
            collectFromRecord(item, links);
         }
         break;
      case "notebook_info":
      case "notebook_mutation":
      case "notebook_block_mutation":
      case "notebook_multi_block_mutation":
      case "notebook_block_list":
      case "notebook_data_list":
         add(describeNotebookResult(record));
         break;
      case "notebook_batch":
         for (const item of asRecords(record.notebooks)) {
            collectFromRecord(item, links);
         }
         break;
      case "notebook_block_batch":
         for (const item of asRecords(record.blocks)) {
            collectFromRecord(item, links);
         }
         break;
      default:
         break;
   }
};

/**
 * Extracts links to session artifacts (data tables, charts, notebooks) from a
 * typed tool result payload. Links are deduplicated in encounter order.
 */
export const collectToolResultArtifacts = (
   result: unknown
): ToolArtifactLink[] => {
   const record = parseToolResultRecord(result);
   if (!record) {
      return [];
   }
   const links: ToolArtifactLink[] = [];
   collectFromRecord(record, links);
   return links;
};
