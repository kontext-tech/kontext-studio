import { formatTimeAgo } from "@kontext-tech/common";
import { translate } from "@kontext-tech/i18n";
import type { CatalogConnection } from "@kontext-tech/schema";

export interface ReadinessStatus {
   color: string;
   label: string;
}

/**
 * Map a catalog connection's readiness to a tag.
 *
 * Some surfaces distinguish a queued sync from an in-progress one; others
 * collapse both into "Syncing". Pass `distinguishQueued` to opt into the
 * former.
 */
export const getReadinessStatusFor = (
   reason: string | null | undefined,
   isReady: boolean | undefined,
   { distinguishQueued = false }: { distinguishQueued?: boolean } = {}
): ReadinessStatus => {
   if (isReady) {
      return {
         color: "green",
         label: translate("projects", "dataSources.readiness.ready")
      };
   }

   switch (reason) {
      case "disabled":
         return {
            color: "default",
            label: translate("projects", "dataSources.readiness.disabled")
         };
      case "queued":
         return distinguishQueued
            ? {
                 color: "gold",
                 label: translate("projects", "dataSources.readiness.queued")
              }
            : {
                 color: "processing",
                 label: translate("projects", "dataSources.readiness.syncing")
              };
      case "running":
         return {
            color: "processing",
            label: translate("projects", "dataSources.readiness.syncing")
         };
      case "failed":
         return {
            color: "red",
            label: translate("projects", "dataSources.readiness.failed")
         };
      default:
         return {
            color: "default",
            label: translate("projects", "dataSources.readiness.notSynced")
         };
   }
};

export const getReadinessStatus = (
   connection: CatalogConnection
): ReadinessStatus =>
   getReadinessStatusFor(connection.readinessReason, connection.isQueryReady);

export const getReadinessDescription = (connection: CatalogConnection) => {
   if (connection.isQueryReady) {
      return translate("projects", "dataSources.readinessDescriptions.ready");
   }

   switch (connection.readinessReason) {
      case "disabled":
         return translate(
            "projects",
            "dataSources.readinessDescriptions.disabled"
         );
      case "queued":
         return translate(
            "projects",
            "dataSources.readinessDescriptions.queued"
         );
      case "running":
         return translate(
            "projects",
            "dataSources.readinessDescriptions.running"
         );
      case "failed":
         return (
            connection.lastSyncError ||
            translate("projects", "dataSources.readinessDescriptions.failed")
         );
      default:
         return translate(
            "projects",
            "dataSources.readinessDescriptions.notSynced"
         );
   }
};

const getConnectionLocationLabel = (connection: CatalogConnection) => {
   const { config } = connection;

   if (config.databasePath) {
      return config.databasePath;
   }

   const hostLabel =
      config.host || translate("projects", "dataSources.hostNotConfigured");
   const targetLabel = config.databaseName || config.serviceName;
   return targetLabel ? `${hostLabel} / ${targetLabel}` : hostLabel;
};

export const getConnectionDetailsLine = (connection: CatalogConnection) => {
   const parts = [getConnectionLocationLabel(connection)];

   if (connection.lastValidatedAt) {
      parts.push(
         translate("projects", "dataSources.validatedAgo", {
            time: formatTimeAgo(connection.lastValidatedAt)
         })
      );
   }

   if (connection.lastSyncedAt) {
      parts.push(
         translate("projects", "dataSources.syncedAgo", {
            time: formatTimeAgo(connection.lastSyncedAt)
         })
      );
   }

   return parts.join(" • ");
};

export const getLatestWarning = (connection: CatalogConnection) => {
   if (connection.lastSyncStatus === "failed") {
      return connection.lastSyncError || null;
   }

   if ((connection.healthStatus || "").toLowerCase() === "failed") {
      return connection.validationError || null;
   }

   return null;
};
