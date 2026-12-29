import { translate } from "@kontext-tech/i18n";
import {
   unwrapAccountResult,
   useAccountSettingsMutation,
   useAccountSettingsQuery
} from "@/hooks/useAccountSettings";
import type { FileAccessSettings } from "@kontext-tech/schema";
import { useMutation, useQueryClient } from "@tanstack/react-query";

const FILE_ACCESS_QUERY_KEY = ["settings", "file-access"] as const;
const LOAD_FAILED = translate("settings", "fileAccess.loadFailed");
const UPDATE_FAILED = translate("settings", "fileAccess.updateFailed");

/**
 * Reads and updates the locally granted files and folders. The settings
 * endpoints only exist in the local runtime, so callers pass `enabled` from
 * the site features.
 */
export function useFileAccessSettings(options?: { enabled?: boolean }) {
   const { accountService, query } =
      useAccountSettingsQuery<FileAccessSettings>({
         queryKey: FILE_ACCESS_QUERY_KEY,
         enabled: options?.enabled,
         fallbackMessage: LOAD_FAILED,
         fetcher: (service) => service.getFileAccessSettings()
      });
   const queryClient = useQueryClient();

   const save = useAccountSettingsMutation<FileAccessSettings, string[]>({
      queryKey: FILE_ACCESS_QUERY_KEY,
      fallbackMessage: UPDATE_FAILED,
      mutate: (service, allowedPaths) =>
         service.updateFileAccessSettings({ allowedPaths })
   });

   // Reads the latest server state before appending so a grant triggered from a
   // form cannot overwrite folders added elsewhere since this page loaded.
   const addPath = useMutation<FileAccessSettings, Error, string>({
      mutationFn: async (folder) => {
         const current = unwrapAccountResult(
            await accountService.getFileAccessSettings(),
            LOAD_FAILED
         );
         if (current.allowedPaths.includes(folder)) {
            return current;
         }

         return unwrapAccountResult(
            await accountService.updateFileAccessSettings({
               allowedPaths: [...current.allowedPaths, folder]
            }),
            UPDATE_FAILED
         );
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
