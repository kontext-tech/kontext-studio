/// <reference types="jest" />

import { ArtifactType } from "@kontext-tech/schema";
import {
   collectToolResultArtifacts,
   getToolCallVisualStatus,
   hasToolArguments,
   parseToolArguments,
   parseToolResultRecord
} from "../toolResult";

describe("toolResult helpers", () => {
   it("parses JSON string and structured results", () => {
      expect(parseToolResultRecord('{"success":true}')).toEqual({
         success: true
      });
      expect(parseToolResultRecord({ success: true })).toEqual({
         success: true
      });
      expect(parseToolResultRecord("not json")).toBeNull();
      expect(parseToolResultRecord(null)).toBeNull();
   });

   it("parses tool arguments and detects emptiness", () => {
      expect(parseToolArguments('{"code":"print(1)"}')).toEqual({
         code: "print(1)"
      });
      expect(hasToolArguments({})).toBe(false);
      expect(hasToolArguments({ code: "print(1)" })).toBe(true);
      expect(hasToolArguments(null)).toBe(false);
   });

   it("derives the visual status of a tool call", () => {
      expect(
         getToolCallVisualStatus({
            status: "started",
            toolCallError: null,
            result: null
         })
      ).toBe("running");
      expect(
         getToolCallVisualStatus({
            status: "completed",
            toolCallError: null,
            result: { success: true, message: "ok" }
         })
      ).toBe("success");
      expect(
         getToolCallVisualStatus({
            status: "error",
            toolCallError: "boom",
            result: null
         })
      ).toBe("failed");
      expect(
         getToolCallVisualStatus({
            status: "completed",
            toolCallError: null,
            result: { success: false, message: "failed" }
         })
      ).toBe("failed");
   });

   it("collects artifact links from SQL, chart, notebook, and batch results", () => {
      const sqlLinks = collectToolResultArtifacts({
         type: "sql_execution",
         success: true,
         message: "ok",
         dataRef: { dataId: "data-1", tableName: "orders" }
      });
      expect(sqlLinks).toEqual([
         {
            artifactId: "data-1",
            artifactType: ArtifactType.DataTable,
            title: "orders"
         }
      ]);

      const batchLinks = collectToolResultArtifacts({
         type: "sql_execution_batch",
         success: true,
         message: "ok",
         results: [
            {
               type: "sql_execution",
               success: true,
               message: "ok",
               dataRef: { dataId: "data-2", tableName: "customers" }
            },
            {
               type: "sql_execution",
               success: true,
               message: "ok",
               dataRef: { dataId: "data-1", tableName: "orders" }
            }
         ]
      });
      expect(batchLinks.map((link) => link.artifactId)).toEqual([
         "data-2",
         "data-1"
      ]);

      const chartLinks = collectToolResultArtifacts({
         type: "chart_mutation",
         success: true,
         message: "ok",
         chartId: "chart-1",
         chart: { name: "Revenue" },
         dataId: "data-1"
      });
      expect(chartLinks).toEqual([
         {
            artifactId: "chart-1",
            artifactType: ArtifactType.Chart,
            title: "Revenue"
         },
         { artifactId: "data-1", artifactType: ArtifactType.DataTable }
      ]);

      const notebookLinks = collectToolResultArtifacts({
         type: "notebook_info",
         success: true,
         message: "ok",
         notebookId: "nb-1",
         notebook: { title: "Sales Notebook" }
      });
      expect(notebookLinks).toEqual([
         {
            artifactId: "nb-1",
            artifactType: ArtifactType.Notebook,
            title: "Sales Notebook"
         }
      ]);
   });

   it("collects saved Python tables and openDataTable actions", () => {
      const links = collectToolResultArtifacts({
         type: "python_execution",
         success: true,
         message: "ok",
         savedTables: [{ dataTableId: "dt-1", title: "Saved", rowCount: 3 }],
         actions: [
            {
               actionType: "openDataTable",
               sequence: 1,
               payload: { dataId: "dt-2", title: "Opened" }
            }
         ]
      });

      expect(links).toEqual([
         {
            artifactId: "dt-1",
            artifactType: ArtifactType.DataTable,
            title: "Saved"
         },
         {
            artifactId: "dt-2",
            artifactType: ArtifactType.DataTable,
            title: "Opened"
         }
      ]);
   });
});
