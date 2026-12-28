import {
   useJsonFileHelpers,
   type UseFileWorkflowReturn
} from "@kontext-tech/file";
import { translate } from "@kontext-tech/i18n";
import type { ChartDocument, FileModel } from "@kontext-tech/schema";
import { useCallback } from "react";
import { CHART_FILE_EXTENSION } from "../constants";

type ChartFileWorkflow = Pick<
   UseFileWorkflowReturn,
   "fetchFile" | "getFileBlob" | "updateFile"
>;

export interface UseChartFileHelpersReturn {
   loadChart: (
      fileId: string,
      options?: {
         artifactContent?: string | ChartDocument;
         fallbackTitle?: string;
      }
   ) => Promise<{
      chart: ChartDocument | null;
      file: FileModel | null;
      error: string | null;
   }>;
   saveChart: (
      fileId: string,
      chart: ChartDocument,
      name?: string
   ) => Promise<{
      success: boolean;
      file?: FileModel;
   }>;
}

export const useChartFileHelpers = (
   fileWorkflow: ChartFileWorkflow
): UseChartFileHelpersReturn => {
   const { loadJsonFile, saveJsonFile } = useJsonFileHelpers(fileWorkflow);

   const loadChart = useCallback(
      async (
         fileId: string,
         options?: {
            artifactContent?: string | ChartDocument;
            fallbackTitle?: string;
         }
      ) => {
         const { document, file, error } = await loadJsonFile<ChartDocument>(
            fileId,
            {
               artifactContent: options?.artifactContent,
               parseDocument: (parsed: unknown) =>
                  ((parsed as Record<string, unknown>).chart ??
                     parsed) as ChartDocument,
               parseErrorMessage: translate("chart", "files.parseError"),
               loadErrorMessage: translate("chart", "files.loadError")
            }
         );

         return { chart: document, file, error };
      },
      [loadJsonFile]
   );

   const saveChart = useCallback(
      async (fileId: string, chart: ChartDocument, name?: string) => {
         return saveJsonFile(fileId, chart, {
            documentName: name,
            fallbackName:
               chart.name || translate("chart", "files.untitledChart"),
            extension: CHART_FILE_EXTENSION
         });
      },
      [saveJsonFile]
   );

   return {
      loadChart,
      saveChart
   };
};
