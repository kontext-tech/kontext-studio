import { useApiErrorHandler } from "@/hooks/useApiErrorHandler";
import { useService } from "@kontext-tech/app-runtime/hooks";
import { translate } from "@kontext-tech/i18n";
import { FileService, useFileService } from "@kontext-tech/file";
import { CatalogService } from "@kontext-tech/project";
import type {
   CatalogConnection,
   FileFormatType,
   ProjectModel
} from "@kontext-tech/schema";
import { useQueries, useQuery } from "@tanstack/react-query";
import { useMemo } from "react";
import { projectDataSummaryQueryKeys } from "./queryKeys";

const SOURCE_FILE_TYPES: FileFormatType[] = [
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

const sourceFilesQueryOptions = (
   fileService: FileService,
   projectId?: string
) => ({
   queryKey: projectDataSummaryQueryKeys.sourceFiles(projectId),
   enabled: Boolean(projectId),
   staleTime: 30_000,
   queryFn: async () => {
      if (!projectId) {
         throw new Error(translate("projects", "errors.noProject"));
      }
      const response = await fileService.getPaginatedFiles(
         projectId,
         1,
         1,
         undefined,
         SOURCE_FILE_TYPES
      );
      if (!response.succeed || !response.data) {
         throw new Error(translate("projects", "errors.loadProjectFiles"));
      }
      return response.data.totalCount;
   }
});

const connectionsQueryOptions = (
   catalogService: CatalogService,
   projectId?: string
) => ({
   queryKey: projectDataSummaryQueryKeys.connections(projectId),
   enabled: Boolean(projectId),
   staleTime: 30_000,
   queryFn: async () => {
      if (!projectId) {
         throw new Error(translate("projects", "errors.noProject"));
      }
      const response = await catalogService.listConnections(projectId);
      if (!response.succeed || !response.data) {
         throw new Error(translate("projects", "errors.loadDataSources"));
      }
      return response.data;
   }
});

const isExternalConnection = (connection: CatalogConnection) =>
   connection.enabled !== false &&
   connection.providerKind !== "iceberg_internal";

/**
 * Whether a project has data to analyze: an uploaded document or a connection
 * beyond the default internal lakehouse.
 */
export function useProjectDataSummary(projectId?: string) {
   const apiErrorHandler = useApiErrorHandler();
   const fileService = useFileService(apiErrorHandler);
   const catalogService = useService(CatalogService, apiErrorHandler);

   const sourceFilesQuery = useQuery(
      sourceFilesQueryOptions(fileService, projectId)
   );
   const connectionsQuery = useQuery(
      connectionsQueryOptions(catalogService, projectId)
   );

   const fileCount = sourceFilesQuery.data ?? 0;
   const externalSourceCount = (connectionsQuery.data ?? []).filter(
      isExternalConnection
   ).length;

   return {
      fileCount,
      externalSourceCount,
      hasData: fileCount > 0 || externalSourceCount > 0,
      isLoading: sourceFilesQuery.isLoading || connectionsQuery.isLoading,
      isError: sourceFilesQuery.isError || connectionsQuery.isError
   };
}

interface WorkspaceDataSummary {
   fileCount: number;
   externalSourceCount: number;
   hasData: boolean;
   isLoading: boolean;
   isError: boolean;
}

/** Workspace-wide data readiness: true when any project has data. */
export function useWorkspaceDataSummary(
   projects: ProjectModel[] = []
): WorkspaceDataSummary {
   const apiErrorHandler = useApiErrorHandler();
   const fileService = useFileService(apiErrorHandler);
   const catalogService = useService(CatalogService, apiErrorHandler);

   const projectIds = useMemo(
      () =>
         projects
            .map((project) => project.id)
            .filter((id): id is string => Boolean(id)),
      [projects]
   );

   const sourceFilesQueries = useQueries({
      queries: projectIds.map((projectId) =>
         sourceFilesQueryOptions(fileService, projectId)
      )
   });
   const connectionsQueries = useQueries({
      queries: projectIds.map((projectId) =>
         connectionsQueryOptions(catalogService, projectId)
      )
   });

   const fileCount = sourceFilesQueries.reduce(
      (total, query) => total + (query.data ?? 0),
      0
   );
   const externalSourceCount = connectionsQueries.reduce(
      (total, query) =>
         total + (query.data ?? []).filter(isExternalConnection).length,
      0
   );

   return {
      fileCount,
      externalSourceCount,
      hasData: fileCount > 0 || externalSourceCount > 0,
      isLoading:
         projectIds.length > 0 &&
         (sourceFilesQueries.some((query) => query.isLoading) ||
            connectionsQueries.some((query) => query.isLoading)),
      isError:
         sourceFilesQueries.some((query) => query.isError) ||
         connectionsQueries.some((query) => query.isError)
   };
}
