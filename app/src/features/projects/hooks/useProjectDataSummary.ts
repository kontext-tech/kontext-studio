import { useApiErrorHandler } from "@/hooks/useApiErrorHandler";
import { useService } from "@kontext-tech/app-runtime/hooks";
import { useFileService } from "@kontext-tech/file";
import { CatalogService } from "@kontext-tech/project";
import type { CatalogConnection, FileFormatType } from "@kontext-tech/schema";
import { useQuery } from "@tanstack/react-query";

export const SOURCE_FILE_TYPES: FileFormatType[] = [
   "CSV",
   "Parquet",
   "JSON",
   "JSONL",
   "TSV",
   "Excel",
   "PDF",
   "Markdown",
   "Text"
];

/**
 * Whether a project has data to analyze: an uploaded document or a connection
 * beyond the default internal lakehouse.
 */
export function useProjectDataSummary(projectId?: string) {
   const apiErrorHandler = useApiErrorHandler();
   const fileService = useFileService(apiErrorHandler);
   const catalogService = useService(CatalogService, apiErrorHandler);

   const sourceFilesQuery = useQuery<number>({
      queryKey: ["project", projectId, "data-summary", "source-files"],
      enabled: Boolean(projectId),
      staleTime: 30_000,
      queryFn: async () => {
         if (!projectId) {
            throw new Error("No project to check");
         }
         const response = await fileService.getPaginatedFiles(
            projectId,
            1,
            1,
            undefined,
            SOURCE_FILE_TYPES
         );
         if (!response.succeed || !response.data) {
            throw new Error("Failed to load project files");
         }
         return response.data.totalCount;
      }
   });

   const connectionsQuery = useQuery<CatalogConnection[]>({
      queryKey: ["project", projectId, "data-summary", "connections"],
      enabled: Boolean(projectId),
      staleTime: 30_000,
      queryFn: async () => {
         if (!projectId) {
            throw new Error("No project to check");
         }
         const response = await catalogService.listConnections(projectId);
         if (!response.succeed || !response.data) {
            throw new Error("Failed to load data sources");
         }
         return response.data;
      }
   });

   const fileCount = sourceFilesQuery.data ?? 0;
   const externalSourceCount = (connectionsQuery.data ?? []).filter(
      (connection) =>
         connection.enabled !== false &&
         connection.providerKind !== "iceberg_internal"
   ).length;

   return {
      fileCount,
      externalSourceCount,
      hasData: fileCount > 0 || externalSourceCount > 0,
      isLoading: sourceFilesQuery.isLoading || connectionsQuery.isLoading,
      isError: sourceFilesQuery.isError || connectionsQuery.isError
   };
}
