import {
   getModelProcessingMeta,
   type ApiErrorResult
} from "@kontext-tech/common";
import { translate, useTranslation } from "@kontext-tech/i18n";
import { DeleteOutlined, RightOutlined } from "@kontext-tech/icons";
import { useService } from "@kontext-tech/app-runtime/hooks";
import type {
   FoundationModel,
   ModelConnection,
   ModelConnectionCredentialRefs,
   ModelConnectionKind,
   ModelConnectionProviderConfig,
   ModelProviderDefinition
} from "@kontext-tech/schema";
import type { UiFeedback } from "@kontext-tech/ui";
import {
   Alert,
   AutoComplete,
   Button,
   Card,
   Col,
   Collapse,
   Empty,
   Flex,
   Form,
   Input,
   Modal,
   Row,
   Select,
   Space,
   Switch,
   Tabs,
   Tag,
   Typography,
   theme
} from "antd";
import {
   forwardRef,
   useCallback,
   useEffect,
   useImperativeHandle,
   useMemo,
   useState
} from "react";
import { ModelProviderService } from "../ModelProviderService";
import {
   filterFoundationModelsForProvider,
   getConfiguredCredentialLabels,
   getCredentialFieldMeta,
   getDefaultEndpointBaseUrl,
   getEffectiveConfigFields,
   getEffectiveCredentialFields,
   getProviderDefinition,
   getProviderFormCopy,
   getProviderLabel,
   getValidationMeta,
   getVisibleCredentialFields,
   pruneCredentialRefs,
   pruneProviderConfig,
   type CredentialFieldName
} from "./modelProviderFormConfig";

const { Paragraph, Text, Title } = Typography;

export interface ModelProviderSettingsPanelProps {
   errorHandler?: (error: ApiErrorResult) => Promise<void>;
   loadFoundationModels: () => Promise<FoundationModel[]>;
   ui?: UiFeedback;
}

export interface ModelProviderSettingsPanelHandle {
   openAddConnection: () => void;
}

type SupportedModelOption = {
   label: string;
   value: string;
   description?: string | null;
};

type ReasoningEffortValue = "low" | "medium" | "high";

type ConnectionFormValues = {
   connectionKind: ModelConnectionKind;
   canonicalModelId?: string;
   displayName?: string;
   providerConfig?: ModelConnectionProviderConfig;
   credentialInputs?: Partial<ModelConnectionCredentialRefs>;
   reasoningEffort?: ReasoningEffortValue;
   enabled?: boolean;
   isDefault?: boolean;
};

const getRequestErrorMessage = (
   fallbackMessage: string,
   error?: { title?: string; messages?: string[] }
) => error?.messages?.[0] || error?.title || fallbackMessage;

const getUnknownErrorMessage = (error: unknown, fallbackMessage: string) =>
   error instanceof Error && error.message ? error.message : fallbackMessage;

const isLocalProcessing = (label: string): boolean => label === "Local";

export const ModelProviderSettingsPanel = forwardRef<
   ModelProviderSettingsPanelHandle,
   ModelProviderSettingsPanelProps
>(function ModelProviderSettingsPanel(
   { errorHandler, loadFoundationModels, ui },
   ref
) {
   const { t } = useTranslation("account");
   const modelProviderService = useService(ModelProviderService, errorHandler);
   const [connections, setConnections] = useState<ModelConnection[]>([]);
   const [providerDefinitions, setProviderDefinitions] = useState<
      ModelProviderDefinition[]
   >([]);
   const [form] = Form.useForm<ConnectionFormValues>();
   const [editingConnection, setEditingConnection] =
      useState<ModelConnection | null>(null);
   const [isEditorOpen, setIsEditorOpen] = useState(false);
   const [advancedOpen, setAdvancedOpen] = useState(false);
   const [testingConnectionId, setTestingConnectionId] = useState<
      string | null
   >(null);
   const [activeConnectionKind, setActiveConnectionKind] = useState<string>("");
   const { token } = theme.useToken();
   const [foundationModels, setFoundationModels] = useState<FoundationModel[]>(
      []
   );
   const [foundationModelLoadError, setFoundationModelLoadError] = useState<
      string | null
   >(null);
   const watchedConnectionKind = Form.useWatch("connectionKind", form);
   const watchedCanonicalModelId = Form.useWatch("canonicalModelId", form);
   const watchedEndpointBaseUrl = Form.useWatch(
      ["providerConfig", "endpointBaseUrl"],
      form
   );
   const selectedProviderDefinition = useMemo(
      () =>
         getProviderDefinition(
            providerDefinitions,
            watchedConnectionKind ?? null
         ),
      [providerDefinitions, watchedConnectionKind]
   );
   const modelProcessingMeta = getModelProcessingMeta(
      watchedConnectionKind,
      watchedEndpointBaseUrl ||
         selectedProviderDefinition?.defaultEndpointBaseUrl
   );
   const effectiveConfigFields = useMemo(
      () => getEffectiveConfigFields(selectedProviderDefinition),
      [selectedProviderDefinition]
   );
   const visibleCredentialFields = useMemo(
      () => getVisibleCredentialFields(selectedProviderDefinition),
      [selectedProviderDefinition]
   );
   const effectiveCredentialFields = useMemo(
      () => getEffectiveCredentialFields(selectedProviderDefinition),
      [selectedProviderDefinition]
   );
   const isEditingActiveConnectionKind =
      editingConnection !== null &&
      editingConnection.connectionKind === watchedConnectionKind;
   const existingCredentialRefs = isEditingActiveConnectionKind
      ? editingConnection.credentialRefs
      : undefined;
   const existingApiKeyRef = isEditingActiveConnectionKind
      ? editingConnection.secretRef ||
        editingConnection.credentialRefs?.apiKeyRef
      : undefined;

   useEffect(() => {
      let isCancelled = false;

      const loadInitialData = async () => {
         const [connectionsResult, providersResult, foundationModelsResult] =
            await Promise.allSettled([
               modelProviderService.getModelProviders(),
               modelProviderService.getModelProviderDefinitions(),
               loadFoundationModels()
            ]);

         if (isCancelled) {
            return;
         }

         if (connectionsResult.status === "fulfilled") {
            if (
               connectionsResult.value.succeed &&
               connectionsResult.value.data
            ) {
               setConnections(connectionsResult.value.data);
            }
         } else {
            console.error(
               "Failed to load model providers",
               connectionsResult.reason
            );
         }

         if (providersResult.status === "fulfilled") {
            if (providersResult.value.succeed && providersResult.value.data) {
               const nextProviderDefinitions = providersResult.value.data;
               setProviderDefinitions(nextProviderDefinitions);
               setActiveConnectionKind(
                  (current) =>
                     current || nextProviderDefinitions[0]?.connectionKind || ""
               );
            }
         } else {
            console.error(
               "Failed to load model provider definitions",
               providersResult.reason
            );
         }

         if (foundationModelsResult.status === "fulfilled") {
            setFoundationModels(foundationModelsResult.value);
            setFoundationModelLoadError(null);
            return;
         }

         const errorMessage = getUnknownErrorMessage(
            foundationModelsResult.reason,
            translate("account", "errors.loadCatalog")
         );
         setFoundationModels([]);
         setFoundationModelLoadError(errorMessage);
         ui?.error(errorMessage);
         console.error(
            "Failed to load curated foundation models",
            foundationModelsResult.reason
         );
      };

      void loadInitialData();

      return () => {
         isCancelled = true;
      };
   }, [loadFoundationModels, modelProviderService, ui]);

   useEffect(() => {
      if (
         providerDefinitions.length > 0 &&
         !providerDefinitions.some(
            (definition) => definition.connectionKind === activeConnectionKind
         )
      ) {
         setActiveConnectionKind(providerDefinitions[0]?.connectionKind || "");
      }
   }, [activeConnectionKind, providerDefinitions]);

   const filteredModels = useMemo(
      () =>
         filterFoundationModelsForProvider(
            foundationModels,
            watchedConnectionKind
         ),
      [foundationModels, watchedConnectionKind]
   );
   const modelOptions = useMemo<SupportedModelOption[]>(
      () =>
         filteredModels.map((model) => ({
            label: model.name,
            value: model.canonicalModelId,
            description: model.description
         })),
      [filteredModels]
   );
   const selectedFoundationModel = useMemo(
      () =>
         foundationModels.find(
            (model) => model.canonicalModelId === watchedCanonicalModelId
         ),
      [foundationModels, watchedCanonicalModelId]
   );
   const showReasoningEffort = Boolean(
      selectedFoundationModel?.reasoningSupported
   );
   const connectionKindTabItems = useMemo(
      () =>
         providerDefinitions.map((providerDefinition) => ({
            key: providerDefinition.connectionKind,
            label: `${providerDefinition.displayName} (${connections.filter((connection) => connection.connectionKind === providerDefinition.connectionKind).length})`
         })),
      [connections, providerDefinitions]
   );
   const visibleConnections = useMemo(
      () =>
         activeConnectionKind
            ? connections.filter(
                 (connection) =>
                    connection.connectionKind === activeConnectionKind
              )
            : connections,
      [activeConnectionKind, connections]
   );

   const resetEditorState = useCallback(() => {
      setEditingConnection(null);
      setAdvancedOpen(false);
      form.resetFields();
      setIsEditorOpen(false);
   }, [form]);

   const openEditor = useCallback(
      (connectionKind: string, connection?: ModelConnection | null) => {
         const providerDefinition = getProviderDefinition(
            providerDefinitions,
            connectionKind
         );
         const endpointBaseUrl =
            connection?.providerConfig?.endpointBaseUrl ||
            connection?.endpointBaseUrl ||
            getDefaultEndpointBaseUrl(providerDefinition);

         form.resetFields();
         form.setFieldsValue({
            connectionKind: connectionKind as ModelConnectionKind,
            canonicalModelId: connection?.canonicalModelId,
            displayName: connection?.displayName,
            providerConfig: {
               endpointBaseUrl,
               region: connection?.providerConfig?.region,
               projectId: connection?.providerConfig?.projectId,
               location: connection?.providerConfig?.location,
               apiVersion: connection?.providerConfig?.apiVersion
            },
            credentialInputs: {},
            reasoningEffort: connection?.reasoningEffort ?? undefined,
            enabled: connection?.enabled ?? true,
            isDefault: connection?.isDefault ?? false
         });
         setEditingConnection(connection ?? null);
         setAdvancedOpen(false);
         setIsEditorOpen(true);
      },
      [form, providerDefinitions]
   );

   const handleOpenAddModal = useCallback(() => {
      const defaultConnectionKind =
         activeConnectionKind ||
         providerDefinitions[0]?.connectionKind ||
         "lm_studio";
      openEditor(defaultConnectionKind, null);
   }, [activeConnectionKind, openEditor, providerDefinitions]);

   const handleQuickConnect = useCallback(
      (connectionKind: string) => {
         const providerDefinition = getProviderDefinition(
            providerDefinitions,
            connectionKind
         );
         const defaultModelId = providerDefinition?.defaultModelId || undefined;
         const curatedModel = defaultModelId
            ? foundationModels.find(
                 (model) => model.canonicalModelId === defaultModelId
              )
            : undefined;

         openEditor(connectionKind, null);
         form.setFieldsValue({
            canonicalModelId: defaultModelId,
            displayName:
               curatedModel?.name ||
               providerDefinition?.displayName ||
               connectionKind
         });
      },
      [form, foundationModels, openEditor, providerDefinitions]
   );

   useImperativeHandle(
      ref,
      () => ({
         openAddConnection: handleOpenAddModal
      }),
      [handleOpenAddModal]
   );

   const handleEdit = (connection: ModelConnection) => {
      openEditor(connection.connectionKind, connection);
   };

   const handleDelete = async (id: string) => {
      const result = await modelProviderService.deleteModelProvider(id);
      if (result.succeed) {
         setConnections((previousConnections) =>
            previousConnections.filter((connection) => connection.id !== id)
         );
         if (editingConnection?.id === id) {
            resetEditorState();
         }
         ui?.success(t("messages.providerRemoved"));
         return;
      }

      ui?.error(getRequestErrorMessage(t("errors.removeFailed"), result.error));
   };

   const handleTestConnection = async (connection: ModelConnection) => {
      if (!connection.id) {
         return;
      }

      setTestingConnectionId(connection.id);
      try {
         const result = await modelProviderService.validateModelProvider(
            connection.id
         );

         if (result.succeed && result.data) {
            const { status, message } = result.data;
            setConnections((previousConnections) =>
               previousConnections.map((item) =>
                  item.id === connection.id
                     ? { ...item, validationState: status }
                     : item
               )
            );
            const feedback =
               message ??
               (status === "valid"
                  ? t("validation.verified")
                  : status === "pending"
                    ? t("validation.checkPending")
                    : status === "invalid"
                      ? t("validation.checkFailed")
                      : t("validation.checkUnknown"));
            if (status === "valid") {
               ui?.success(feedback);
            } else if (status === "invalid") {
               ui?.error(feedback);
            } else {
               ui?.warning(feedback);
            }
            return;
         }

         ui?.error(
            getRequestErrorMessage(t("errors.testFailed"), result.error)
         );
      } finally {
         setTestingConnectionId(null);
      }
   };

   const handleConnectionKindChange = (connectionKind: string) => {
      const providerDefinition = getProviderDefinition(
         providerDefinitions,
         connectionKind
      );

      form.setFieldsValue({
         canonicalModelId: undefined,
         displayName: undefined,
         providerConfig: {
            endpointBaseUrl: getDefaultEndpointBaseUrl(providerDefinition),
            region: undefined,
            projectId: undefined,
            location: undefined,
            apiVersion: undefined
         },
         credentialInputs: {}
      });
   };

   const handleFoundationModelChange = (foundationModelId: string) => {
      const foundationModel = foundationModels.find(
         (model) => model.canonicalModelId === foundationModelId
      );

      if (foundationModel) {
         form.setFieldValue("displayName", foundationModel.name);
      }
   };

   const handleCancelEdit = () => {
      resetEditorState();
   };

   const handleSubmit = async () => {
      try {
         const values = await form.validateFields();

         const canonicalModelId = values.canonicalModelId?.trim();
         if (!canonicalModelId || !values.connectionKind) {
            ui?.error(t("errors.modelIdRequired"));
            return;
         }

         const providerDefinition = getProviderDefinition(
            providerDefinitions,
            values.connectionKind
         );
         if (!providerDefinition) {
            ui?.error(t("errors.providerUnavailable"));
            return;
         }

         // The runtime provider model name is derived server-side from curated
         // metadata (or the canonical id for custom models), so the form only
         // needs to send the canonical model id.
         const curatedModel = foundationModels.find(
            (model) => model.canonicalModelId === canonicalModelId
         );

         const providerConfig = pruneProviderConfig(
            { ...values.providerConfig },
            providerDefinition
         );
         const credentialRefs = pruneCredentialRefs(
            {
               apiKeyRef:
                  values.credentialInputs?.apiKeyRef ||
                  existingApiKeyRef ||
                  undefined,
               accessKeyIdRef:
                  values.credentialInputs?.accessKeyIdRef ||
                  existingCredentialRefs?.accessKeyIdRef ||
                  undefined,
               secretAccessKeyRef:
                  values.credentialInputs?.secretAccessKeyRef ||
                  existingCredentialRefs?.secretAccessKeyRef ||
                  undefined,
               sessionTokenRef:
                  values.credentialInputs?.sessionTokenRef ||
                  existingCredentialRefs?.sessionTokenRef ||
                  undefined
            },
            providerDefinition
         );
         const hasConfiguredCredentials = Boolean(
            credentialRefs && Object.values(credentialRefs).some(Boolean)
         );

         const connectionData: ModelConnection = {
            id: editingConnection?.id,
            sourceType: editingConnection?.sourceType ?? "user_managed",
            adapterType: providerDefinition.adapterType,
            connectionKind: values.connectionKind,
            canonicalModelId,
            displayName:
               values.displayName || curatedModel?.name || canonicalModelId,
            providerConfig,
            credentialRefs,
            endpointBaseUrl: providerConfig?.endpointBaseUrl,
            secretRef: credentialRefs?.apiKeyRef,
            secretConfigured: hasConfiguredCredentials,
            reasoningEffort: values.reasoningEffort,
            isDefault: Boolean(values.isDefault),
            enabled: values.enabled !== false,
            validationState: editingConnection?.validationState ?? "unknown",
            ownerId: editingConnection?.ownerId
         };

         if (editingConnection?.id) {
            const result = await modelProviderService.updateModelProvider(
               editingConnection.id,
               connectionData
            );

            if (result.succeed && result.data) {
               const updatedConnection = result.data;
               setConnections((previousConnections): ModelConnection[] =>
                  previousConnections.map((connection) =>
                     connection.id === editingConnection.id
                        ? updatedConnection
                        : connection
                  )
               );
               ui?.success(t("messages.providerUpdated"));
               resetEditorState();
               return;
            }

            ui?.error(
               getRequestErrorMessage(t("errors.updateFailed"), result.error)
            );
            return;
         }

         const result =
            await modelProviderService.createModelProvider(connectionData);

         if (result.succeed && result.data) {
            const createdConnection = result.data;
            setConnections((previousConnections): ModelConnection[] => [
               ...previousConnections,
               createdConnection
            ]);
            ui?.success(t("messages.providerAdded"));
            resetEditorState();
            return;
         }

         ui?.error(getRequestErrorMessage(t("errors.addFailed"), result.error));
      } catch (error) {
         // Provider fields live inside the collapsed "Advanced settings" panel
         // in guided mode, so reveal them when validation fails.
         setAdvancedOpen(true);
         console.error("Validation failed", error);
      }
   };

   const editorTitle = editingConnection
      ? t("editor.editTitle")
      : t("editor.addTitle");
   const providerCopy = getProviderFormCopy(watchedConnectionKind);
   const showEndpointField =
      effectiveConfigFields.required.has("endpointBaseUrl") ||
      effectiveConfigFields.optional.has("endpointBaseUrl") ||
      Boolean(selectedProviderDefinition?.supportsCustomEndpoint) ||
      Boolean(selectedProviderDefinition?.defaultEndpointBaseUrl);
   const showRegionField =
      effectiveConfigFields.required.has("region") ||
      effectiveConfigFields.optional.has("region");
   const showProjectIdField =
      effectiveConfigFields.required.has("projectId") ||
      effectiveConfigFields.optional.has("projectId");
   const showLocationField =
      effectiveConfigFields.required.has("location") ||
      effectiveConfigFields.optional.has("location");
   const showApiVersionField =
      effectiveConfigFields.required.has("apiVersion") ||
      effectiveConfigFields.optional.has("apiVersion");
   const showAdvancedSettings =
      showEndpointField ||
      showRegionField ||
      showProjectIdField ||
      showLocationField ||
      showApiVersionField;

   const quickConnectDefinitions = useMemo(
      () =>
         ["ollama", "lm_studio"]
            .map(
               (connectionKind) =>
                  getProviderDefinition(providerDefinitions, connectionKind) ??
                  null
            )
            .filter(
               (definition): definition is ModelProviderDefinition =>
                  definition !== null
            ),
      [providerDefinitions]
   );

   const providerSettingsFields = (
      <Row gutter={token.marginMD}>
         {showEndpointField && (
            <Col span={12}>
               <Form.Item
                  name={["providerConfig", "endpointBaseUrl"]}
                  label={t("fields.baseUrl")}
                  rules={[
                     {
                        required:
                           effectiveConfigFields.required.has(
                              "endpointBaseUrl"
                           ),
                        message: t("errors.baseUrlRequired")
                     },
                     {
                        type: "url",
                        message: t("errors.invalidUrl")
                     }
                  ]}
               >
                  <Input
                     placeholder={
                        providerCopy.endpointPlaceholder ||
                        getDefaultEndpointBaseUrl(selectedProviderDefinition) ||
                        "https://api.example.com/v1"
                     }
                  />
               </Form.Item>
            </Col>
         )}

         {showRegionField && (
            <Col span={12}>
               <Form.Item
                  name={["providerConfig", "region"]}
                  label={t("fields.awsRegion")}
                  rules={[
                     {
                        required: effectiveConfigFields.required.has("region"),
                        message: t("errors.awsRegionRequired")
                     }
                  ]}
               >
                  <Input placeholder="ap-southeast-2" />
               </Form.Item>
            </Col>
         )}

         {showProjectIdField && (
            <Col span={12}>
               <Form.Item
                  name={["providerConfig", "projectId"]}
                  label={t("fields.gcpProjectId")}
                  rules={[
                     {
                        required:
                           effectiveConfigFields.required.has("projectId"),
                        message: t("errors.projectIdRequired")
                     }
                  ]}
               >
                  <Input placeholder="my-gcp-project" />
               </Form.Item>
            </Col>
         )}

         {showLocationField && (
            <Col span={12}>
               <Form.Item
                  name={["providerConfig", "location"]}
                  label={t("fields.gcpLocation")}
                  rules={[
                     {
                        required:
                           effectiveConfigFields.required.has("location"),
                        message: t("errors.locationRequired")
                     }
                  ]}
               >
                  <Input placeholder="us-central1" />
               </Form.Item>
            </Col>
         )}

         {showApiVersionField && (
            <Col span={12}>
               <Form.Item
                  name={["providerConfig", "apiVersion"]}
                  label={t("fields.azureApiVersion")}
                  rules={[
                     {
                        required:
                           effectiveConfigFields.required.has("apiVersion"),
                        message: t("errors.apiVersionRequired")
                     }
                  ]}
               >
                  <Input placeholder="2024-10-21" />
               </Form.Item>
            </Col>
         )}
      </Row>
   );

   const connectionListContent =
      connections.length === 0 ? (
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
                                 <Text
                                    type="secondary"
                                    style={{ fontSize: 12 }}
                                 >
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
         <Space
            direction="vertical"
            size={token.sizeSM}
            style={{ width: "100%" }}
         >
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
                                 color={
                                    connection.enabled ? "success" : "default"
                                 }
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
                                          ? configuredCredentialLabels.join(
                                               ", "
                                            )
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
                              onClick={() =>
                                 void handleTestConnection(connection)
                              }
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

   return (
      <>
         {foundationModelLoadError && (
            <Alert
               type="error"
               showIcon
               message={t("errors.catalogUnavailable")}
               description={foundationModelLoadError}
               style={{ marginBottom: token.marginMD }}
            />
         )}

         {connectionKindTabItems.length > 1 && (
            <Tabs
               type="line"
               activeKey={activeConnectionKind}
               onChange={setActiveConnectionKind}
               items={connectionKindTabItems}
               style={{ marginBottom: token.marginMD }}
            />
         )}

         {connectionListContent}

         <Modal
            title={editorTitle}
            open={isEditorOpen}
            onCancel={handleCancelEdit}
            onOk={handleSubmit}
            okText={
               editingConnection
                  ? t("editor.updateButton")
                  : t("editor.addButton")
            }
            width={1000}
            style={{ top: token.marginLG }}
            styles={{
               body: {
                  maxHeight: "72vh",
                  overflowY: "auto",
                  overflowX: "hidden"
               }
            }}
            destroyOnHidden
         >
            <Form form={form} layout="vertical">
               <Paragraph
                  type="secondary"
                  style={{ marginBottom: token.marginMD }}
               >
                  {providerCopy.basicsDescription}
               </Paragraph>

               <Alert
                  type={
                     isLocalProcessing(modelProcessingMeta.label)
                        ? "success"
                        : "info"
                  }
                  showIcon
                  message={t("endpointBanner", {
                     label: modelProcessingMeta.displayLabel
                  })}
                  description={modelProcessingMeta.description}
                  style={{ marginBottom: token.marginMD }}
               />

               <Row gutter={token.marginLG}>
                  <Col xs={24} lg={14}>
                     <Space
                        direction="vertical"
                        size="middle"
                        style={{ width: "100%" }}
                     >
                        <Form.Item
                           name="connectionKind"
                           label={t("fields.provider")}
                           rules={[{ required: true }]}
                        >
                           <Select
                              onChange={handleConnectionKindChange}
                              options={providerDefinitions.map(
                                 (providerDefinition) => ({
                                    label: providerDefinition.displayName,
                                    value: providerDefinition.connectionKind
                                 })
                              )}
                           />
                        </Form.Item>

                        <Form.Item
                           name="canonicalModelId"
                           label={t("fields.model")}
                           rules={[
                              {
                                 required: true,
                                 message: t("errors.modelRequired")
                              }
                           ]}
                           extra={
                              foundationModelLoadError
                                 ? foundationModelLoadError
                                 : t("fields.modelHelp")
                           }
                        >
                           <AutoComplete
                              placeholder="e.g. openai/gpt-4o-mini"
                              options={modelOptions}
                              onChange={handleFoundationModelChange}
                              filterOption={(inputValue, option) =>
                                 (option?.label ?? "")
                                    .toString()
                                    .toLowerCase()
                                    .includes(inputValue.toLowerCase()) ||
                                 (option?.value ?? "")
                                    .toString()
                                    .toLowerCase()
                                    .includes(inputValue.toLowerCase())
                              }
                           />
                        </Form.Item>

                        <Form.Item
                           name="displayName"
                           label={t("fields.displayName")}
                           rules={[
                              {
                                 required: true,
                                 message: t("errors.displayNameRequired")
                              }
                           ]}
                        >
                           <Input
                              placeholder={providerCopy.displayNamePlaceholder}
                           />
                        </Form.Item>

                        {showReasoningEffort && (
                           <Form.Item
                              name="reasoningEffort"
                              label={t("fields.thinkingLevel")}
                              extra={t("fields.thinkingLevelHelp")}
                           >
                              <Select
                                 allowClear
                                 placeholder={t("fields.providerDefault")}
                                 options={[
                                    { label: t("thinking.low"), value: "low" },
                                    {
                                       label: t("thinking.medium"),
                                       value: "medium"
                                    },
                                    {
                                       label: t("thinking.high"),
                                       value: "high"
                                    }
                                 ]}
                              />
                           </Form.Item>
                        )}

                        {showAdvancedSettings && (
                           <Collapse
                              ghost
                              size="small"
                              activeKey={
                                 advancedOpen ? ["provider-settings"] : []
                              }
                              onChange={(keys) =>
                                 setAdvancedOpen(keys.length > 0)
                              }
                              items={[
                                 {
                                    key: "provider-settings",
                                    label: (
                                       <Text
                                          type="secondary"
                                          style={{ fontSize: 13 }}
                                       >
                                          {t("fields.advancedSettings")}
                                       </Text>
                                    ),
                                    // Keep required fields mounted so
                                    // form.validateFields() still checks
                                    // them while the panel is collapsed.
                                    forceRender: true,
                                    children: providerSettingsFields
                                 }
                              ]}
                           />
                        )}
                     </Space>
                  </Col>

                  <Col xs={24} lg={10}>
                     <Space
                        direction="vertical"
                        size="large"
                        style={{ width: "100%" }}
                     >
                        <Space
                           direction="vertical"
                           size="middle"
                           style={{ width: "100%" }}
                        >
                           <Text strong>{t("sections.availability")}</Text>
                           <Paragraph
                              type="secondary"
                              style={{ marginBottom: 0 }}
                           >
                              {t("sections.availabilityHelp")}
                           </Paragraph>

                           <Form.Item
                              name="enabled"
                              label={t("fields.enabled")}
                              valuePropName="checked"
                              style={{ marginBottom: token.marginSM }}
                           >
                              <Switch />
                           </Form.Item>

                           <Form.Item
                              name="isDefault"
                              label={t("fields.defaultProvider")}
                              valuePropName="checked"
                              style={{ marginBottom: 0 }}
                           >
                              <Switch />
                           </Form.Item>
                        </Space>

                        <Space
                           direction="vertical"
                           size="middle"
                           style={{ width: "100%" }}
                        >
                           <Text strong>{t("sections.authentication")}</Text>
                           <Paragraph
                              type="secondary"
                              style={{ marginBottom: 0 }}
                           >
                              {providerCopy.authDescription}
                           </Paragraph>

                           {editingConnection && (
                              <Space wrap size={[token.sizeXXS, token.sizeXXS]}>
                                 <Text type="secondary">
                                    {t("fields.existingCredentials")}
                                 </Text>
                                 {getConfiguredCredentialLabels(
                                    editingConnection
                                 ).length > 0 ? (
                                    getConfiguredCredentialLabels(
                                       editingConnection
                                    ).map((label) => (
                                       <Tag key={label} color="success">
                                          {label}
                                       </Tag>
                                    ))
                                 ) : (
                                    <Tag color="default">
                                       {t("connection.notSet")}
                                    </Tag>
                                 )}
                              </Space>
                           )}

                           {visibleCredentialFields.length === 0 ? (
                              <Text type="secondary">
                                 {t("fields.noStoredCredentials")}
                              </Text>
                           ) : (
                              visibleCredentialFields.map((fieldName) => {
                                 const fieldMeta =
                                    getCredentialFieldMeta(fieldName);
                                 const existingValue =
                                    fieldName === "apiKeyRef"
                                       ? existingApiKeyRef
                                       : existingCredentialRefs?.[
                                            fieldName as CredentialFieldName
                                         ];

                                 return (
                                    <Form.Item
                                       key={fieldName}
                                       name={["credentialInputs", fieldName]}
                                       label={fieldMeta.label}
                                       rules={[
                                          {
                                             required:
                                                effectiveCredentialFields.required.has(
                                                   fieldName
                                                ) && !existingValue,
                                             message: t(
                                                "errors.fieldRequired",
                                                {
                                                   field: fieldMeta.label
                                                }
                                             )
                                          }
                                       ]}
                                       extra={
                                          editingConnection
                                             ? fieldMeta.editHelp
                                             : fieldMeta.createHelp
                                       }
                                    >
                                       <Input.Password
                                          placeholder={fieldMeta.placeholder}
                                          autoComplete="current-password"
                                       />
                                    </Form.Item>
                                 );
                              })
                           )}
                        </Space>
                     </Space>
                  </Col>
               </Row>
            </Form>
         </Modal>
      </>
   );
});

ModelProviderSettingsPanel.displayName = "ModelProviderSettingsPanel";

export default ModelProviderSettingsPanel;
