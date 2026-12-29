import { translate } from "@kontext-tech/i18n";
import {
   useAccountSettingsMutation,
   useAccountSettingsQuery
} from "@/hooks/useAccountSettings";
import type {
   CodeExecutionSettings,
   PythonExecutionApprovalMode
} from "@kontext-tech/schema";

const CODE_EXECUTION_SETTINGS_QUERY_KEY = [
   "settings",
   "code-execution"
] as const;

/**
 * Reads and updates the installation default for new-chat Python approval.
 * The settings endpoints only exist in the local runtime, so callers pass
 * `enabled` from the site features.
 */
export function useCodeExecutionSettings(options?: { enabled?: boolean }) {
   const { query } = useAccountSettingsQuery<CodeExecutionSettings>({
      queryKey: CODE_EXECUTION_SETTINGS_QUERY_KEY,
      enabled: options?.enabled,
      fallbackMessage: translate("settings", "codeExecution.loadFailed"),
      fetcher: (service) => service.getCodeExecutionSettings()
   });

   const update = useAccountSettingsMutation<
      CodeExecutionSettings,
      PythonExecutionApprovalMode
   >({
      queryKey: CODE_EXECUTION_SETTINGS_QUERY_KEY,
      fallbackMessage: translate("settings", "codeExecution.saveFailed"),
      mutate: (service, defaultPythonExecutionApprovalMode) =>
         service.updateCodeExecutionSettings({
            defaultPythonExecutionApprovalMode
         })
   });

   return {
      settings: query.data ?? null,
      defaultApprovalMode: query.data?.defaultPythonExecutionApprovalMode,
      isLoading: query.isLoading,
      errorMessage: query.error instanceof Error ? query.error.message : null,
      refresh: () => query.refetch(),
      updateDefaultApprovalMode: update.mutateAsync,
      isSaving: update.isPending,
      saveErrorMessage:
         update.error instanceof Error ? update.error.message : null
   };
}
