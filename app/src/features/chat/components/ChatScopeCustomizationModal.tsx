import { getReadinessDescription } from "@/features/projects/components/data-sources/presentation";
import { useCatalogScope } from "@/features/chat/hooks/useCatalogScope";
import type {
   CatalogConnection,
   CatalogSourceKind
} from "@kontext-tech/schema";
import { LoadingSpinner } from "@kontext-tech/ui";
import { Button, Modal, Select, Typography } from "antd";
import { useMemo } from "react";

const CATALOG_PROVIDER_LABELS: Record<CatalogSourceKind, string> = {
   iceberg_internal: "Internal Iceberg",
   duckdb_external: "DuckDB",
   mysql_external: "MySQL",
   oracle_external: "Oracle",
   postgresql_external: "PostgreSQL",
   sqlserver_external: "SQL Server",
   sqlite_external: "SQLite"
};

const isCatalogSourceKind = (value: string): value is CatalogSourceKind =>
   value in CATALOG_PROVIDER_LABELS;

const getCatalogProviderLabel = (providerKind?: string) =>
   providerKind && isCatalogSourceKind(providerKind)
      ? CATALOG_PROVIDER_LABELS[providerKind]
      : providerKind || "Data Source";

const getConnectionDescription = (connection: CatalogConnection) =>
   connection.isQueryReady
      ? connection.description ||
        getCatalogProviderLabel(connection.providerKind)
      : getReadinessDescription(connection);

interface ChatScopeCustomizationModalProps {
   open: boolean;
   onClose: () => void;
   scopeSummary: string;
   scope: ReturnType<typeof useCatalogScope>;
}

/**
 * The "Choose Connected Source" modal behind the context scope button on the
 * new-chat page.
 */
export const ChatScopeCustomizationModal = ({
   open,
   onClose,
   scopeSummary,
   scope
}: ChatScopeCustomizationModalProps) => {
   const {
      connections,
      namespaces,
      entities,
      selectedConnectionId,
      selectedNamespace,
      selectedEntityId,
      selectedConnection,
      isEntitiesLoading,
      hasLoadedEntities,
      loadEntities,
      selectConnection,
      selectNamespace,
      selectEntity
   } = scope;

   const connectionOptions = useMemo(
      () =>
         connections.map((connection) => ({
            label: connection.displayName,
            value: connection.id,
            disabled: !connection.isQueryReady,
            description: getConnectionDescription(connection)
         })),
      [connections]
   );

   const namespaceOptions = useMemo(
      () =>
         namespaces.map((namespace) => ({
            label: namespace.displayName || namespace.name,
            value: namespace.name,
            description:
               namespace.entityCount > 0
                  ? `${namespace.entityCount} table${
                       namespace.entityCount === 1 ? "" : "s"
                    }`
                  : "Schema"
         })),
      [namespaces]
   );

   const tableOptions = useMemo(
      () =>
         entities.map((entity) => ({
            label: entity.displayName || entity.entityName,
            value: entity.id,
            description: `${entity.namespaceName}.${entity.entityName}`
         })),
      [entities]
   );

   const isConnectionReady = Boolean(selectedConnection?.isQueryReady);

   return (
      <Modal
         title="Choose Connected Source"
         open={open}
         onCancel={onClose}
         footer={
            <Button type="primary" onClick={onClose}>
               Done
            </Button>
         }
         width={560}
         destroyOnHidden
      >
         <div
            style={{
               display: "flex",
               flexDirection: "column",
               gap: 16
            }}
         >
            <div>
               <Typography.Paragraph
                  type="secondary"
                  style={{ marginBottom: scopeSummary ? 4 : 0 }}
               >
                  Pick a connected source for this chat, then optionally narrow
                  it to a schema or table.
               </Typography.Paragraph>
               {scopeSummary && (
                  <Typography.Text type="secondary" style={{ fontSize: 12 }}>
                     Current scope: {scopeSummary}
                  </Typography.Text>
               )}
            </div>

            <div>
               <Typography.Text strong>Connected Source</Typography.Text>
               <Select
                  showSearch
                  size="large"
                  style={{ width: "100%", marginTop: 6 }}
                  placeholder="Choose a connected source"
                  value={selectedConnectionId}
                  optionFilterProp="label"
                  options={connectionOptions}
                  optionRender={(option) => (
                     <div style={{ padding: "4px 0" }}>
                        <div style={{ fontWeight: 500 }}>
                           {option.data.label}
                        </div>
                        <div
                           style={{
                              fontSize: 12,
                              lineHeight: 1.4,
                              opacity: 0.7
                           }}
                        >
                           {String(option.data.description)}
                        </div>
                     </div>
                  )}
                  onChange={(value) => {
                     if (typeof value === "string") {
                        void selectConnection(value);
                     }
                  }}
               />
            </div>

            <div>
               <Typography.Text strong>Schema</Typography.Text>
               <Typography.Paragraph
                  type="secondary"
                  style={{ marginBottom: 6 }}
               >
                  Optional. Leave blank to chat across the selected source.
               </Typography.Paragraph>
               <Select
                  allowClear
                  showSearch
                  size="large"
                  style={{ width: "100%" }}
                  placeholder={
                     isConnectionReady
                        ? "Choose a schema"
                        : "Select a ready source first"
                  }
                  value={selectedNamespace}
                  optionFilterProp="label"
                  options={namespaceOptions}
                  optionRender={(option) => (
                     <div style={{ padding: "4px 0" }}>
                        <div style={{ fontWeight: 500 }}>
                           {option.data.label}
                        </div>
                        <div
                           style={{
                              fontSize: 12,
                              lineHeight: 1.4,
                              opacity: 0.7
                           }}
                        >
                           {String(option.data.description)}
                        </div>
                     </div>
                  )}
                  onChange={(value) => {
                     void selectNamespace(
                        typeof value === "string" ? value : undefined
                     );
                  }}
                  disabled={!isConnectionReady}
               />
            </div>

            <div>
               <Typography.Text strong>Table</Typography.Text>
               <Typography.Paragraph
                  type="secondary"
                  style={{ marginBottom: 6 }}
               >
                  Optional. Pin one table after choosing a schema.
               </Typography.Paragraph>
               <Select
                  allowClear
                  showSearch
                  size="large"
                  style={{ width: "100%" }}
                  placeholder={
                     isEntitiesLoading
                        ? "Loading tables..."
                        : selectedNamespace
                          ? "Choose a table"
                          : "Select a schema first"
                  }
                  value={selectedEntityId}
                  loading={isEntitiesLoading}
                  optionFilterProp="label"
                  options={tableOptions}
                  optionRender={(option) => (
                     <div style={{ padding: "4px 0" }}>
                        <div style={{ fontWeight: 500 }}>
                           {option.data.label}
                        </div>
                        <div
                           style={{
                              fontSize: 12,
                              lineHeight: 1.4,
                              opacity: 0.7
                           }}
                        >
                           {String(option.data.description)}
                        </div>
                     </div>
                  )}
                  notFoundContent={
                     isEntitiesLoading ? (
                        <LoadingSpinner />
                     ) : (
                        "No tables found in this schema"
                     )
                  }
                  disabled={!isConnectionReady || !selectedNamespace}
                  onDropdownVisibleChange={(visible) => {
                     if (
                        visible &&
                        selectedNamespace &&
                        !hasLoadedEntities &&
                        !isEntitiesLoading
                     ) {
                        void loadEntities();
                     }
                  }}
                  onChange={(value) =>
                     selectEntity(typeof value === "string" ? value : undefined)
                  }
               />
            </div>
         </div>
      </Modal>
   );
};
