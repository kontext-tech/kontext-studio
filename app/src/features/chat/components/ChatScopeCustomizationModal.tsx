import { getReadinessDescription } from "@/features/projects/components/data-sources/presentation";
import { useCatalogScope } from "@/features/chat/hooks/useCatalogScope";
import type {
   CatalogConnection,
   CatalogProviderDefinition
} from "@kontext-tech/schema";
import { useTranslation } from "@kontext-tech/i18n";
import { LoadingSpinner } from "@kontext-tech/ui";
import { Button, Modal, Select, Typography } from "antd";
import { useMemo } from "react";

const getConnectionDescription = (
   connection: CatalogConnection,
   providerLabels: Map<string, string>,
   fallbackLabel: string
) =>
   connection.isQueryReady
      ? connection.description ||
        providerLabels.get(connection.providerKind) ||
        connection.providerKind ||
        fallbackLabel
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
   const { t } = useTranslation("chat");
   const {
      providers,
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

   const providerLabels = useMemo(
      () =>
         new Map<string, string>(
            (providers as CatalogProviderDefinition[]).map((provider) => [
               provider.providerKind,
               provider.displayName
            ])
         ),
      [providers]
   );

   const connectionOptions = useMemo(
      () =>
         connections.map((connection) => ({
            label: connection.displayName,
            value: connection.id,
            disabled: !connection.isQueryReady,
            description: getConnectionDescription(
               connection,
               providerLabels,
               t("scope.dataSourceFallback")
            )
         })),
      [connections, providerLabels, t]
   );

   const namespaceOptions = useMemo(
      () =>
         namespaces.map((namespace) => ({
            label: namespace.displayName || namespace.name,
            value: namespace.name,
            description:
               namespace.entityCount > 0
                  ? t("scope.tableCount", { count: namespace.entityCount })
                  : t("scope.schema")
         })),
      [namespaces, t]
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
         title={t("scope.title")}
         open={open}
         onCancel={onClose}
         footer={
            <Button type="primary" onClick={onClose}>
               {t("actions.done")}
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
                  {t("scope.description")}
               </Typography.Paragraph>
               {scopeSummary && (
                  <Typography.Text type="secondary" style={{ fontSize: 12 }}>
                     {t("scope.currentScope", { scope: scopeSummary })}
                  </Typography.Text>
               )}
            </div>

            <div>
               <Typography.Text strong>
                  {t("scope.connectedSource")}
               </Typography.Text>
               <Select
                  showSearch
                  size="large"
                  style={{ width: "100%", marginTop: 6 }}
                  placeholder={t("scope.chooseConnectedSource")}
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
               <Typography.Text strong>{t("scope.schema")}</Typography.Text>
               <Typography.Paragraph
                  type="secondary"
                  style={{ marginBottom: 6 }}
               >
                  {t("scope.schemaDescription")}
               </Typography.Paragraph>
               <Select
                  allowClear
                  showSearch
                  size="large"
                  style={{ width: "100%" }}
                  placeholder={
                     isConnectionReady
                        ? t("scope.chooseSchema")
                        : t("scope.selectReadySourceFirst")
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
               <Typography.Text strong>{t("scope.tableLabel")}</Typography.Text>
               <Typography.Paragraph
                  type="secondary"
                  style={{ marginBottom: 6 }}
               >
                  {t("scope.tableDescription")}
               </Typography.Paragraph>
               <Select
                  allowClear
                  showSearch
                  size="large"
                  style={{ width: "100%" }}
                  placeholder={
                     isEntitiesLoading
                        ? t("scope.loadingTables")
                        : selectedNamespace
                          ? t("scope.chooseTable")
                          : t("scope.selectSchemaFirst")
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
                        t("scope.noTablesFound")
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
