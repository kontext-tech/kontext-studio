import { getModelProcessingMeta } from "@kontext-tech/common";
import { useTranslation } from "@kontext-tech/i18n";
import { DeleteOutlined, RightOutlined } from "@kontext-tech/icons";
import type {
   FoundationModel,
   ModelConnection,
   ModelProviderDefinition
} from "@kontext-tech/schema";
import { Button, Card, Empty, Flex, Space, Tag, Typography, theme } from "antd";
import type React from "react";
import {
   getConfiguredCredentialLabels,
   getDefaultEndpointBaseUrl,
   getProviderDefinition,
   getProviderLabel,
   getValidationMeta
} from "./modelProviderFormConfig";

const { Text, Title } = Typography;

export interface ModelProviderConnectionListProps {
   connections: ModelConnection[];
   visibleConnections: ModelConnection[];
   providerDefinitions: ModelProviderDefinition[];
   foundationModels: FoundationModel[];
   quickConnectDefinitions: ModelProviderDefinition[];
   testingConnectionId: string | null;
   handleQuickConnect: (connectionKind: string) => void;
   handleTestConnection: (connection: ModelConnection) => void;
   handleEdit: (connection: ModelConnection) => void;
   handleDelete: (id: string) => void;
}

const isLocalProcessing = (label: string): boolean => label === "Local";

export const ModelProviderConnectionList: React.FC<
   ModelProviderConnectionListProps
> = ({
   connections,
   visibleConnections,
   providerDefinitions,
   foundationModels,
   quickConnectDefinitions,
   testingConnectionId,
   handleQuickConnect,
   handleTestConnection,
   handleEdit,
   handleDelete
}) => {
   const { t } = useTranslation("account");
   const { token } = theme.useToken();

   return connections.length === 0 ? (
      <Empty
         image={Empty.PRESENTED_IMAGE_SIMPLE}
         description={
            <Space
               direction="vertical"
               size={4}
               style={{ textAlign: "center" }}
            >
               <Text strong>{t("empty.title")}</Text>
               <Text type="secondary">{t("empty.description")}</Text>
            </Space>
         }
      >
         {quickConnectDefinitions.length > 0 && (
            <Space
               direction="vertical"
               size={token.sizeSM}
               style={{ width: "100%", maxWidth: 480 }}
            >
               {quickConnectDefinitions.map((definition) => {
                  const modelId = definition.defaultModelId || undefined;
                  const modelName = modelId
                     ? foundationModels.find(
                          (model) => model.canonicalModelId === modelId
                       )?.name
                     : undefined;
                  return (
                     <Card
                        key={definition.connectionKind}
                        size="small"
                        hoverable
                        onClick={() =>
                           handleQuickConnect(definition.connectionKind)
                        }
                        style={{ textAlign: "left" }}
                     >
                        <Flex align="center" justify="space-between" gap={8}>
                           <Space
                              direction="vertical"
                              size={0}
                              style={{ minWidth: 0 }}
                           >
                              <Text strong>
                                 {t("quickConnect.connect", {
                                    provider: definition.displayName
                                 })}
                              </Text>
                              <Text type="secondary" style={{ fontSize: 12 }}>
                                 {t("quickConnect.modelAtEndpoint", {
                                    model:
                                       modelName ??
                                       t("quickConnect.defaultLocalModel"),
                                    endpoint:
                                       getDefaultEndpointBaseUrl(definition)
                                 })}
                              </Text>
                           </Space>
                           <RightOutlined
                              style={{ color: token.colorTextTertiary }}
                           />
                        </Flex>
                     </Card>
                  );
               })}
            </Space>
         )}
      </Empty>
   ) : visibleConnections.length === 0 ? (
      <Empty
         image={Empty.PRESENTED_IMAGE_SIMPLE}
         description={
            <Space
               direction="vertical"
               size={4}
               style={{ textAlign: "center" }}
            >
               <Text strong>{t("empty.typeTitle")}</Text>
               <Text type="secondary">{t("empty.typeDescription")}</Text>
            </Space>
         }
      />
   ) : (
      <Space direction="vertical" size={token.sizeSM} style={{ width: "100%" }}>
         {visibleConnections.map((connection) => {
            const validationMeta = getValidationMeta(
               connection.validationState
            );
            const configuredCredentialLabels =
               getConfiguredCredentialLabels(connection);
            const connectionProcessingMeta = getModelProcessingMeta(
               connection.connectionKind,
               connection.providerConfig?.endpointBaseUrl ||
                  connection.endpointBaseUrl ||
                  getDefaultEndpointBaseUrl(
                     getProviderDefinition(
                        providerDefinitions,
                        connection.connectionKind
                     )
                  )
            );

            return (
               <Card
                  key={connection.id ?? connection.canonicalModelId}
                  size="small"
                  style={{ backgroundColor: token.colorFillAlter }}
                  styles={{ body: { padding: token.padding } }}
               >
                  <Flex
                     align="start"
                     justify="space-between"
                     gap={token.sizeSM}
                     wrap
                  >
                     <Space
                        direction="vertical"
                        size={token.sizeXXS}
                        style={{ flex: 1, minWidth: 280 }}
                     >
                        <Space wrap size={[token.sizeXXS, token.sizeXXS]}>
                           <Title level={5} style={{ margin: 0 }}>
                              {connection.displayName}
                           </Title>
                           {connection.isDefault && (
                              <Tag color="blue">{t("status.default")}</Tag>
                           )}
                           <Tag
                              color={connection.enabled ? "success" : "default"}
                           >
                              {connection.enabled
                                 ? t("status.enabled")
                                 : t("status.disabled")}
                           </Tag>
                           <Tag color={validationMeta.color}>
                              {validationMeta.label}
                           </Tag>
                           <Tag
                              color={
                                 isLocalProcessing(
                                    connectionProcessingMeta.label
                                 )
                                    ? "success"
                                    : "warning"
                              }
                              title={connectionProcessingMeta.description}
                           >
                              {connectionProcessingMeta.displayLabel}
                           </Tag>
                        </Space>

                        <Text type="secondary">
                           {t("connection.providerUsingModel", {
                              provider: getProviderLabel(
                                 connection.connectionKind,
                                 providerDefinitions
                              ),
                              model: connection.canonicalModelId
                           })}
                        </Text>

                        <Space wrap size={[token.sizeSM, token.sizeXXS]}>
                           <Text type="secondary">
                              {t("connection.runtimeModel", {
                                 model:
                                    connection.providerConfig
                                       ?.providerModelName ||
                                    connection.providerModelName ||
                                    connection.canonicalModelId
                              })}
                           </Text>
                           <Text type="secondary">
                              {t("connection.credentials", {
                                 credentials:
                                    configuredCredentialLabels.length > 0
                                       ? configuredCredentialLabels.join(", ")
                                       : t("connection.notSet")
                              })}
                           </Text>
                           {connection.providerConfig?.region && (
                              <Text type="secondary">
                                 {t("connection.region", {
                                    region: connection.providerConfig.region
                                 })}
                              </Text>
                           )}
                        </Space>

                        {connection.providerConfig?.endpointBaseUrl && (
                           <Text code>
                              {connection.providerConfig.endpointBaseUrl}
                           </Text>
                        )}
                     </Space>

                     <Space size={token.sizeXXS}>
                        <Button
                           type="link"
                           size="small"
                           loading={testingConnectionId === connection.id}
                           disabled={
                              !connection.id || testingConnectionId !== null
                           }
                           onClick={() => void handleTestConnection(connection)}
                        >
                           {t("connection.test")}
                        </Button>
                        <Button
                           type="link"
                           size="small"
                           onClick={() => handleEdit(connection)}
                        >
                           {t("actions.edit")}
                        </Button>
                        <Button
                           type="text"
                           danger
                           size="small"
                           icon={<DeleteOutlined />}
                           onClick={() =>
                              connection.id && handleDelete(connection.id)
                           }
                        />
                     </Space>
                  </Flex>
               </Card>
            );
         })}
      </Space>
   );
};
