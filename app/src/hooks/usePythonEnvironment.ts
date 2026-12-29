import { translate } from "@kontext-tech/i18n";
import {
   useAccountSettingsMutation,
   useAccountSettingsQuery
} from "@/hooks/useAccountSettings";
import type { PythonEnvironmentInfo } from "@kontext-tech/schema";

const PYTHON_ENVIRONMENT_QUERY_KEY = ["python-environment"] as const;

/**
 * Reads the local Python runtime details and exposes an explicit "prepare"
 * mutation. React Query owns the cached server state so the page no longer
 * hand-rolls loading/error/refresh state.
 */
export function usePythonEnvironment(options?: { enabled?: boolean }) {
   const { query } = useAccountSettingsQuery<PythonEnvironmentInfo>({
      queryKey: PYTHON_ENVIRONMENT_QUERY_KEY,
      enabled: options?.enabled,
      fallbackMessage: translate("settings", "python.loadFailed"),
      fetcher: (service) => service.getPythonEnvironment()
   });

   const prepare = useAccountSettingsMutation<PythonEnvironmentInfo, void>({
      queryKey: PYTHON_ENVIRONMENT_QUERY_KEY,
      fallbackMessage: translate("settings", "python.prepareError"),
      mutate: (service) => service.preparePythonEnvironment()
   });

   const installPackages = useAccountSettingsMutation<
      PythonEnvironmentInfo,
      string[]
   >({
      queryKey: PYTHON_ENVIRONMENT_QUERY_KEY,
      fallbackMessage: translate("settings", "python.installError"),
      mutate: (service, specs) => service.installPythonPackages({ specs })
   });

   return {
      environment: query.data ?? null,
      isLoading: query.isLoading,
      errorMessage: query.error instanceof Error ? query.error.message : null,
      prepareErrorMessage:
         prepare.error instanceof Error ? prepare.error.message : null,
      isPreparing: prepare.isPending,
      refresh: () => query.refetch(),
      prepare: () => prepare.mutateAsync(),
      installPackages: installPackages.mutateAsync,
      isInstalling: installPackages.isPending,
      installErrorMessage:
         installPackages.error instanceof Error
            ? installPackages.error.message
            : null
   };
}
