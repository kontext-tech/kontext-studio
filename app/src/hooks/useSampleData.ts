import { translate } from "@kontext-tech/i18n";
import {
   useAccountSettingsMutation,
   useAccountSettingsQuery
} from "@/hooks/useAccountSettings";
import type { DatasetProfile, SampleDataSettings } from "@kontext-tech/schema";
import { useEffect } from "react";

const SAMPLE_DATA_QUERY_KEY = ["settings", "sample-data"] as const;

/**
 * Reads sample-project and synthetic dataset status. The endpoints only exist
 * in local mode, so callers pass `enabled` from the site features.
 */
export function useSampleData(options?: { enabled?: boolean }) {
   const loadFailedMessage = translate("settings", "sampleData.loadFailed");
   const actionFailedMessage = translate("settings", "sampleData.actionFailed");
   const { query } = useAccountSettingsQuery<SampleDataSettings>({
      queryKey: SAMPLE_DATA_QUERY_KEY,
      enabled: options?.enabled,
      fallbackMessage: loadFailedMessage,
      fetcher: (service) => service.getSampleDataSettings()
   });

   const restore = useAccountSettingsMutation<
      SampleDataSettings,
      DatasetProfile | undefined
   >({
      queryKey: SAMPLE_DATA_QUERY_KEY,
      fallbackMessage: actionFailedMessage,
      mutate: (service, profile) =>
         service.restoreSampleProject(profile ? { profile } : undefined)
   });

   const download = useAccountSettingsMutation<
      SampleDataSettings,
      DatasetProfile
   >({
      queryKey: SAMPLE_DATA_QUERY_KEY,
      fallbackMessage: actionFailedMessage,
      mutate: (service, profile) => service.downloadDataset({ profile })
   });

   const hasActiveDownload =
      query.data?.profiles.some(
         (profile) =>
            profile.state === "manifest" ||
            profile.state === "downloading" ||
            profile.state === "verifying"
      ) ?? false;
   const refetchSampleData = query.refetch;

   useEffect(() => {
      if (!hasActiveDownload) {
         return;
      }
      const timer = window.setInterval(() => {
         void refetchSampleData();
      }, 1000);
      return () => window.clearInterval(timer);
   }, [hasActiveDownload, refetchSampleData]);

   return {
      settings: query.data ?? null,
      isLoading: query.isLoading,
      errorMessage: query.error instanceof Error ? query.error.message : null,
      refresh: () => query.refetch(),
      restoreSampleProject: (profile?: DatasetProfile) =>
         restore.mutateAsync(profile),
      isRestoring: restore.isPending,
      restoreErrorMessage:
         restore.error instanceof Error ? restore.error.message : null,
      downloadDataset: download.mutateAsync,
      isStartingDownload: download.isPending,
      downloadErrorMessage:
         download.error instanceof Error ? download.error.message : null
   };
}
