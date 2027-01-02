import type { ApiErrorResult } from "@kontext-tech/common";
import { translate } from "@kontext-tech/i18n";
import { useUserStore } from "@kontext-tech/identity";
import { useService } from "@kontext-tech/app-runtime/hooks";
import { useQuery } from "@tanstack/react-query";
import { ModelSelectionService } from "../ModelSelectionService";

export function useModelSelections(
   errorHandler?: (errorResult: ApiErrorResult) => Promise<void>
) {
   const tokens = useUserStore((state) => state.tokens);
   const modelSelectionService = useService(
      ModelSelectionService,
      errorHandler
   );

   return useQuery({
      queryKey: ["modelSelections", tokens?.accessToken] as const,
      queryFn: async () => {
         const response = await modelSelectionService.getModelSelections();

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
