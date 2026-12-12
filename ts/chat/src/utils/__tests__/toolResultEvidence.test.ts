/// <reference types="jest" />

import type { ChatToolCallSegment } from "../../types/chat";
import {
   collectMessageEvidence,
   summarizeToolCall
} from "../toolResultEvidence";

const makeToolCall = (
   overrides: Partial<ChatToolCallSegment> = {}
): ChatToolCallSegment =>
   ({
      segmentType: "tool_call",
      cid: "segment-1",
      parentId: null,
      toolCallId: "tool-call-1",
      toolName: "execute_sql",
      toolArgs: {},
      toolCallError: null,
      result: null,
      status: "completed",
      error: null,
      ...overrides
   }) as ChatToolCallSegment;

const sqlResult = {
   type: "sql_execution",
   success: true,
   message: "Query completed",
   dataRef: {
      dataId: "11111111-1111-1111-1111-111111111111",
      tableName: "orders",
      code: "select region, sum(revenue) from orders group by region",
      language: "sql"
   },
   preview: {
      title: "Result",
      table: { rowCount: 1234, rows: [] }
   }
};

describe("summarizeToolCall", () => {
   it("describes SQL executions with the source table and row count", () => {
      const summary = summarizeToolCall(
         makeToolCall({ result: JSON.stringify(sqlResult) })
      );

      expect(summary).toBe("Queried orders · 1,234 rows");
   });

   it("accepts structured results that are not JSON strings", () => {
      const summary = summarizeToolCall(makeToolCall({ result: sqlResult }));

      expect(summary).toBe("Queried orders · 1,234 rows");
   });

   it("falls back to the table referenced in the SQL", () => {
      const summary = summarizeToolCall(
         makeToolCall({
            result: JSON.stringify({
               ...sqlResult,
               dataRef: {
                  ...sqlResult.dataRef,
                  tableName: undefined
               },
               preview: undefined
            })
         })
      );

      expect(summary).toBe("Queried orders");
   });

   it("describes chart creation with its type and name", () => {
      const summary = summarizeToolCall(
         makeToolCall({
            result: JSON.stringify({
               type: "chart_mutation",
               success: true,
               message: "Chart saved",
               chartId: "22222222-2222-2222-2222-222222222222",
               chart: {
                  name: "Revenue by month",
                  chartType: "bar"
               }
            })
         })
      );

      expect(summary).toBe("Built a bar chart “Revenue by month”");
   });

   it("surfaces failures instead of a success summary", () => {
      expect(
         summarizeToolCall(
            makeToolCall({
               result: JSON.stringify({
                  type: "sql_execution",
                  success: false,
                  message: "Query failed",
                  error: "relation does not exist"
               })
            })
         )
      ).toBe("Failed: relation does not exist");

      expect(
         summarizeToolCall(
            makeToolCall({
               status: "error",
               toolCallError: "tool crashed"
            })
         )
      ).toBe("Failed: tool crashed");
   });

   it("returns null while a call has no result yet", () => {
      expect(summarizeToolCall(makeToolCall({ status: "started" }))).toBeNull();
   });
});

describe("collectMessageEvidence", () => {
   it("links SQL, source table, chart, and saved tables", () => {
      const segments = [
         makeToolCall({
            toolCallId: "sql-call",
            result: JSON.stringify(sqlResult)
         }),
         makeToolCall({
            toolCallId: "chart-call",
            result: JSON.stringify({
               type: "chart_mutation",
               success: true,
               message: "Chart saved",
               chartId: "22222222-2222-2222-2222-222222222222",
               chart: { name: "Revenue by month", chartType: "bar" }
            })
         }),
         makeToolCall({
            toolCallId: "python-call",
            result: JSON.stringify({
               type: "python_execution",
               success: true,
               message: "Ran",
               notebookId: "33333333-3333-3333-3333-333333333333",
               savedTables: [
                  {
                     dataTableId: "44444444-4444-4444-4444-444444444444",
                     title: "Clean orders",
                     rowCount: 42
                  }
               ]
            })
         })
      ];

      const items = collectMessageEvidence(segments);

      expect(items.map((item) => [item.kind, item.label])).toEqual([
         ["sql", "View SQL"],
         ["table", "orders"],
         ["chart", "Revenue by month"],
         ["notebook", "Notebook"],
         ["table", "Clean orders"]
      ]);
      expect(items[0].sql).toContain("from orders");
      expect(items[1].detail).toBe("1,234 rows");
      expect(items[1].artifactId).toBe("11111111-1111-1111-1111-111111111111");
   });

   it("includes evidence from nested sub-agent segments", () => {
      const items = collectMessageEvidence([
         makeToolCall({
            toolCallId: "sql-call",
            parentId: "delegation-call",
            result: JSON.stringify(sqlResult)
         })
      ]);

      expect(items.map((item) => item.kind)).toEqual(["sql", "table"]);
   });

   it("skips failed results and repeated artifacts", () => {
      const items = collectMessageEvidence([
         makeToolCall({
            toolCallId: "sql-call-1",
            result: JSON.stringify(sqlResult)
         }),
         makeToolCall({
            toolCallId: "sql-call-2",
            result: JSON.stringify(sqlResult)
         }),
         makeToolCall({
            toolCallId: "failed-call",
            result: JSON.stringify({
               type: "chart_mutation",
               success: false,
               message: "No chart",
               chartId: "22222222-2222-2222-2222-222222222222"
            })
         })
      ]);

      expect(items).toHaveLength(2);
      expect(
         items.every(
            (item) => item.artifactId !== "22222222-2222-2222-2222-222222222222"
         )
      ).toBe(true);
   });
});
