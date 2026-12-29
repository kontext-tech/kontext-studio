import { AccountService } from "@kontext-tech/account";
import { useService } from "@kontext-tech/app-runtime/hooks";
import type { ApiResult } from "@kontext-tech/common";
import { useApiErrorHandler } from "@/hooks/useApiErrorHandler";
import {
   useMutation,
   useQuery,
   useQueryClient,
   type QueryKey
} from "@tanstack/react-query";

/** Unwrap a settings API result, surfacing the server message when present. */
export function unwrapAccountResult<T>(
   response: ApiResult<T>,
   fallbackMessage: string
): T {
   if (!response.succeed || !response.data) {
      throw new Error(response.error?.messages?.[0] ?? fallbackMessage);
   }
   return response.data;
}

export function useAccountSettingsQuery<T>({
   queryKey,
   enabled,
   fallbackMessage,
   fetcher
}: {
   queryKey: QueryKey;
   enabled?: boolean;
   fallbackMessage: string;
   fetcher: (service: AccountService) => Promise<ApiResult<T>>;
}) {
   const apiErrorHandler = useApiErrorHandler();
   const accountService = useService(AccountService, apiErrorHandler);
   const query = useQuery<T>({
      queryKey,
      enabled: enabled ?? true,
      queryFn: async () =>
         unwrapAccountResult(await fetcher(accountService), fallbackMessage),
      staleTime: 30_000
   });
   return { accountService, query };
}

export function useAccountSettingsMutation<TData, TVariables>({
   queryKey,
   fallbackMessage,
   mutate
}: {
   queryKey: QueryKey;
   fallbackMessage: string;
   mutate: (
      service: AccountService,
      variables: TVariables
   ) => Promise<ApiResult<TData>>;
}) {
   const apiErrorHandler = useApiErrorHandler();
   const accountService = useService(AccountService, apiErrorHandler);
   const queryClient = useQueryClient();
   return useMutation<TData, Error, TVariables>({
      mutationFn: async (variables) =>
         unwrapAccountResult(
            await mutate(accountService, variables),
            fallbackMessage
         ),
      onSuccess: (data) => {
         queryClient.setQueryData(queryKey, data);
      }
   });
}
