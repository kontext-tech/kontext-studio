import { useCatalogScope } from "@/features/chat/hooks/useCatalogScope";
import { useTranslation } from "@kontext-tech/i18n";
import { DatabaseOutlined } from "@kontext-tech/icons";
import { LoadingSpinner } from "@kontext-tech/ui";
import { Button, Flex, Modal, Select, Typography } from "antd";
import { useMemo } from "react";

interface ChatScopeCustomizationModalProps {
   open: boolean;
   onClose: () => void;
   scope: ReturnType<typeof useCatalogScope>;
}

/**
 * "Narrow scope" modal behind the scope control on the new-chat page. The
 * data source is chosen with the cards above the composer; this modal only
 * narrows the chat to a schema or table.
 */
export const ChatScopeCustomizationModal = ({
   open,
   onClose,
   scope
}: ChatScopeCustomizationModalProps) => {
   const { t } = useTranslation("chat");
   const {
      namespaces,
      entities,
      selectedConnection,
      selectedNamespace,
      selectedEntityId,
      isEntitiesLoading,
      hasLoadedEntities,
      loadEntities,
      selectNamespace,
      selectEntity
   } = scope;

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
                  style={{ marginBottom: selectedConnection ? 8 : 0 }}
               >
                  {t("scope.description")}
               </Typography.Paragraph>
               {selectedConnection && (
                  <Flex align="center" gap={6} style={{ minWidth: 0 }}>
                     <DatabaseOutlined style={{ flexShrink: 0 }} />
                     <Typography.Text
                        strong
                        ellipsis={{ tooltip: selectedConnection.displayName }}
                        style={{ minWidth: 0 }}
                     >
                        {selectedConnection.displayName}
                     </Typography.Text>
                  </Flex>
               )}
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
