import { translate } from "@kontext-tech/i18n";
import { useApiErrorHandler } from "@/hooks/useApiErrorHandler";
import { AccountService } from "@kontext-tech/account";
import { useService } from "@kontext-tech/app-runtime/hooks";
import type {
   CodeExecutionSettings,
   PythonExecutionApprovalMode
} from "@kontext-tech/schema";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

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
   const apiErrorHandler = useApiErrorHandler();
   const accountService = useService(AccountService, apiErrorHandler);
   const queryClient = useQueryClient();

   const query = useQuery<CodeExecutionSettings>({
      queryKey: CODE_EXECUTION_SETTINGS_QUERY_KEY,
      enabled: options?.enabled ?? true,
      queryFn: async () => {
         const response = await accountService.getCodeExecutionSettings();

         if (!response.succeed || !response.data) {
            throw new Error(
               response.error?.messages?.[0] ??
                  translate("settings", "codeExecution.loadFailed")
            );
         }

         return response.data;
      },
      staleTime: 30_000
   });

   const update = useMutation({
      mutationFn: async (
         defaultPythonExecutionApprovalMode: PythonExecutionApprovalMode
      ) => {
         const response = await accountService.updateCodeExecutionSettings({
            defaultPythonExecutionApprovalMode
         });

         if (!response.succeed || !response.data) {
            throw new Error(
               response.error?.messages?.[0] ??
                  translate("settings", "codeExecution.saveFailed")
            );
         }

         return response.data;
      },
      onSuccess: (data) => {
         queryClient.setQueryData(CODE_EXECUTION_SETTINGS_QUERY_KEY, data);
      }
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
