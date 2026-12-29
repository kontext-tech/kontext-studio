import { useApiErrorHandler } from "@/hooks/useApiErrorHandler";
import { useDataService } from "@kontext-tech/app-runtime/hooks";
import { translate } from "@kontext-tech/i18n";
import { CatalogService } from "@kontext-tech/project";
import type { CatalogProviderDefinition } from "@kontext-tech/schema";
import { useQuery } from "@tanstack/react-query";

export const catalogProviderQueryKey = (projectId?: string | null) =>
   ["catalog", "providers", projectId ?? ""] as const;

/** Shared query for the server-advertised data-source providers. */
export function useCatalogProviders(projectId?: string | null) {
   const apiErrorHandler = useApiErrorHandler();
   const catalogService = useDataService(CatalogService, apiErrorHandler);

   return useQuery<CatalogProviderDefinition[]>({
      queryKey: catalogProviderQueryKey(projectId),
      enabled: Boolean(projectId),
      staleTime: 5 * 60_000,
      queryFn: async () => {
         const response = await catalogService.listProviders(
            projectId as string
         );
         if (!response.succeed || !response.data) {
            throw new Error(
               response.error?.title ||
                  translate("projects", "dataSources.errors.load")
            );
         }
         return response.data;
      }
   });
}
