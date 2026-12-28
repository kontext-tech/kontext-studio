import { translate } from "@kontext-tech/i18n";
import { useApiErrorHandler } from "@/hooks/useApiErrorHandler";
import { AccountService } from "@kontext-tech/account";
import { useService } from "@kontext-tech/app-runtime/hooks";
import type { FileAccessSettings } from "@kontext-tech/schema";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

const FILE_ACCESS_QUERY_KEY = ["settings", "file-access"] as const;

/**
 * Reads and updates the locally granted files and folders. The settings
 * endpoints only exist in the local runtime, so callers pass `enabled` from
 * the site features.
 */
export function useFileAccessSettings(options?: { enabled?: boolean }) {
   const apiErrorHandler = useApiErrorHandler();
   const accountService = useService(AccountService, apiErrorHandler);
   const queryClient = useQueryClient();

   const query = useQuery<FileAccessSettings>({
      queryKey: FILE_ACCESS_QUERY_KEY,
      enabled: options?.enabled ?? true,
      queryFn: async () => {
         const response = await accountService.getFileAccessSettings();

         if (!response.succeed || !response.data) {
            throw new Error(
               response.error?.messages?.[0] ??
                  translate("settings", "fileAccess.loadFailed")
            );
         }

         return response.data;
      },
      staleTime: 30_000
   });

   const save = useMutation({
      mutationFn: async (allowedPaths: string[]) => {
         const response = await accountService.updateFileAccessSettings({
            allowedPaths
         });

         if (!response.succeed || !response.data) {
            throw new Error(
               response.error?.messages?.[0] ??
                  translate("settings", "fileAccess.updateFailed")
            );
         }

         return response.data;
      },
      onSuccess: (data) => {
         queryClient.setQueryData(FILE_ACCESS_QUERY_KEY, data);
      }
   });

   // Reads the latest server state before appending so a grant triggered from a
   // form cannot overwrite folders added elsewhere since this page loaded.
   const addPath = useMutation({
      mutationFn: async (folder: string) => {
         const current = await accountService.getFileAccessSettings();
         if (!current.succeed || !current.data) {
            throw new Error(
               current.error?.messages?.[0] ??
                  translate("settings", "fileAccess.loadFailed")
            );
         }
         if (current.data.allowedPaths.includes(folder)) {
            return current.data;
         }

         const response = await accountService.updateFileAccessSettings({
            allowedPaths: [...current.data.allowedPaths, folder]
         });
         if (!response.succeed || !response.data) {
            throw new Error(
               response.error?.messages?.[0] ??
                  translate("settings", "fileAccess.updateFailed")
            );
         }
         return response.data;
      },
      onSuccess: (data) => {
         queryClient.setQueryData(FILE_ACCESS_QUERY_KEY, data);
      }
   });

   return {
      settings: query.data ?? null,
      isLoading: query.isLoading,
      errorMessage: query.error instanceof Error ? query.error.message : null,
      refresh: () => query.refetch(),
      saveAllowedPaths: save.mutateAsync,
      addAllowedPath: addPath.mutateAsync,
      isSaving: save.isPending || addPath.isPending,
      saveErrorMessage: save.error instanceof Error ? save.error.message : null
   };
}
