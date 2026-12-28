import type { ApiErrorResult } from "@kontext-tech/common";
import { translate } from "@kontext-tech/i18n";
import { useUserStore } from "@kontext-tech/identity";
import { useService } from "@kontext-tech/app-runtime/hooks";
import { useQuery } from "@tanstack/react-query";
import { ModelCatalogService } from "./ModelCatalogService";

export function useFoundationModels(
   errorHandler?: (errorResult: ApiErrorResult) => Promise<void>
) {
   const tokens = useUserStore((state) => state.tokens);
   const modelCatalogService = useService(ModelCatalogService, errorHandler);

   return useQuery({
      queryKey: ["modelCatalog", tokens?.accessToken] as const,
      queryFn: async () => {
         const response = await modelCatalogService.getCatalog();

         if (!response.succeed || !response.data) {
            throw new Error(
               response.error?.title ||
                  translate("account", "errors.fetchCatalog")
            );
         }

         return response.data;
      },
      enabled: true,
      staleTime: 1000 * 60 * 10
   });
}
