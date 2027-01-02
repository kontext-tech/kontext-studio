import { formatTimeAgo } from "@kontext-tech/common";
import { translate } from "@kontext-tech/i18n";
import type { CatalogConnection } from "@kontext-tech/schema";

interface ReadinessStatus {
   color: string;
   label: string;
}

/** Map a catalog connection's readiness to a tag. */
export const getReadinessStatus = (
   connection: CatalogConnection
): ReadinessStatus => {
   if (connection.isQueryReady) {
      return {
         color: "green",
         label: translate("projects", "dataSources.readiness.ready")
      };
   }

   switch (connection.readinessReason) {
      case "disabled":
         return {
            color: "default",
            label: translate("projects", "dataSources.readiness.disabled")
         };
      case "queued":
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
