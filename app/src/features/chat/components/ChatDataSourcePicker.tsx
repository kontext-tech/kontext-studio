import type { UseCatalogScopeReturn } from "@/features/chat/hooks/useCatalogScope";
import {
   getReadinessDescription,
   getReadinessStatus
} from "@/features/projects/components/data-sources/presentation";
import { useTranslation } from "@kontext-tech/i18n";
import { CheckOutlined, DatabaseOutlined } from "@kontext-tech/icons";
import type {
   CatalogConnection,
   CatalogProviderDefinition
} from "@kontext-tech/schema";
import { Flex, Select, Tag, theme, Typography } from "antd";
import { useMemo } from "react";

const MAX_CARD_SOURCES = 8;

interface ChatDataSourcePickerProps {
   scope: UseCatalogScopeReturn;
}

/**
 * Picks the data source for a new chat. Shows selectable cards for a small
 * number of sources, a compact row for a single source, and a searchable
 * select when there are too many sources to scan.
 */
const ChatDataSourcePicker = ({ scope }: ChatDataSourcePickerProps) => {
   const { token } = theme.useToken();
   const { t } = useTranslation("chat");
   const {
      providers,
      connections,
      selectedConnectionId,
      selectConnection,
      isCatalogLoading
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

   if (connections.length === 0) {
      return null;
   }

   const getProviderLabel = (connection: CatalogConnection) =>
      providerLabels.get(connection.providerKind) ||
      t("scope.dataSourceFallback");

   const heading = (
      <Typography.Text type="secondary" style={{ fontSize: 12 }}>
         {t("newChat.dataSourceLabel")}
      </Typography.Text>
   );

   if (connections.length === 1) {
      const only = connections[0];
      const readiness = getReadinessStatus(only);
      return (
         <Flex
            vertical
            gap={6}
            style={{ maxWidth: 720, margin: "0 auto 12px" }}
         >
            {heading}
            <Flex align="center" gap={8} style={{ minWidth: 0 }}>
               <DatabaseOutlined
                  style={{ color: token.colorTextSecondary, flexShrink: 0 }}
               />
               <Typography.Text
                  strong
                  ellipsis={{ tooltip: only.displayName }}
                  style={{ minWidth: 0 }}
               >
                  {only.displayName}
               </Typography.Text>
               {only.isQueryReady ? (
                  <Typography.Text
                     type="secondary"
                     ellipsis
                     style={{ fontSize: 12, minWidth: 0 }}
                  >
                     {only.description || getProviderLabel(only)}
                  </Typography.Text>
               ) : (
                  <Tag color={readiness.color} style={{ marginInlineEnd: 0 }}>
                     {readiness.label}
                  </Tag>
               )}
            </Flex>
         </Flex>
      );
   }

   if (connections.length > MAX_CARD_SOURCES) {
      return (
         <Flex
            vertical
            gap={6}
            style={{ maxWidth: 720, margin: "0 auto 12px" }}
         >
            {heading}
            <Select
               showSearch
               style={{ width: "100%", maxWidth: 360 }}
               placeholder={t("newChat.chooseDataSource")}
               value={selectedConnectionId}
               optionFilterProp="label"
               loading={isCatalogLoading}
               options={connections
                  .filter((connection) => connection.id)
                  .map((connection) => ({
                     value: connection.id as string,
                     label: connection.displayName,
                     disabled: !connection.isQueryReady,
                     description: connection.isQueryReady
                        ? connection.description || getProviderLabel(connection)
                        : getReadinessDescription(connection)
                  }))}
               optionRender={(option) => (
                  <div style={{ padding: "4px 0" }}>
                     <div style={{ fontWeight: 500 }}>{option.data.label}</div>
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
         </Flex>
      );
   }

   return (
      <Flex
         vertical
         gap={8}
         style={{ maxWidth: 720, margin: "0 auto 12px", width: "100%" }}
      >
         {heading}
         <div
            style={{
               display: "grid",
               gridTemplateColumns: `repeat(${Math.min(connections.length, 3)}, minmax(0, 1fr))`,
               gap: 10
            }}
         >
            {connections.map((connection) => {
               const connectionId = connection.id;
               if (!connectionId) {
                  return null;
               }
               const isSelected = connectionId === selectedConnectionId;
               const providerLabel = getProviderLabel(connection);
               const readiness = getReadinessStatus(connection);
               const showDescription =
                  connection.isQueryReady &&
                  connection.description &&
                  connection.description !== providerLabel;

               return (
                  <button
                     key={connectionId}
                     type="button"
                     className="chat-data-source-card"
                     aria-pressed={isSelected}
                     title={
                        connection.isQueryReady
                           ? connection.description || providerLabel
                           : getReadinessDescription(connection)
                     }
                     disabled={!connection.isQueryReady || isCatalogLoading}
                     onClick={() => {
                        if (!isSelected) {
                           void selectConnection(connectionId);
                        }
                     }}
                     style={{
                        display: "flex",
                        alignItems: "flex-start",
                        gap: 10,
                        width: "100%",
                        height: "100%",
                        minWidth: 0,
                        padding: "12px 14px",
                        textAlign: "left",
                        font: "inherit",
                        color: "inherit",
                        borderRadius: token.borderRadiusLG,
                        border: `1px solid ${
                           isSelected
                              ? token.colorPrimary
                              : token.colorBorderSecondary
                        }`,
                        background: isSelected
                           ? token.colorPrimaryBg
                           : token.colorBgContainer,
                        cursor: connection.isQueryReady
                           ? "pointer"
                           : "not-allowed",
                        opacity: connection.isQueryReady ? 1 : 0.65
                     }}
                  >
                     <DatabaseOutlined
                        style={{
                           fontSize: 16,
                           marginTop: 2,
                           flexShrink: 0,
                           color: isSelected
                              ? token.colorPrimary
                              : token.colorTextSecondary
                        }}
                     />
                     <span
                        style={{
                           display: "flex",
                           flexDirection: "column",
                           gap: 2,
                           flex: 1,
                           minWidth: 0
                        }}
                     >
                        <span
                           style={{
                              display: "flex",
                              alignItems: "center",
                              gap: 6,
                              minWidth: 0
                           }}
                        >
                           <span
                              style={{
                                 fontWeight: 500,
                                 flex: 1,
                                 minWidth: 0,
                                 overflow: "hidden",
                                 textOverflow: "ellipsis",
                                 whiteSpace: "nowrap"
                              }}
                           >
                              {connection.displayName}
                           </span>
                           {isSelected && (
                              <CheckOutlined
                                 style={{
                                    fontSize: 12,
                                    flexShrink: 0,
                                    color: token.colorPrimary
                                 }}
                              />
                           )}
                        </span>
                        <span
                           style={{
                              fontSize: 12,
                              color: token.colorTextSecondary,
                              overflow: "hidden",
                              textOverflow: "ellipsis",
                              whiteSpace: "nowrap"
                           }}
                        >
                           {providerLabel}
                        </span>
                        {connection.isQueryReady ? (
                           showDescription ? (
                              <span
                                 style={{
                                    fontSize: 12,
                                    lineHeight: 1.4,
                                    color: token.colorTextTertiary,
                                    display: "-webkit-box",
                                    WebkitLineClamp: 2,
                                    WebkitBoxOrient: "vertical",
                                    overflow: "hidden"
                                 }}
                              >
                                 {connection.description}
                              </span>
                           ) : null
                        ) : (
                           <Tag
                              color={readiness.color}
                              style={{
                                 marginTop: 4,
                                 marginInlineEnd: 0,
                                 alignSelf: "flex-start"
                              }}
                           >
                              {readiness.label}
                           </Tag>
                        )}
                     </span>
                  </button>
               );
            })}
         </div>
      </Flex>
   );
};

export default ChatDataSourcePicker;
