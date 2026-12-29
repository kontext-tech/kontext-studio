import PageContainer from "@/components/layout/PageContainer";
import ConnectionSettingsFields from "@/features/projects/components/data-sources/ConnectionSettingsFields";
import {
   buildConnectionRequest,
   getAuthTypeLabel,
   getFormValues,
   getProviderFields,
   type CatalogFormValues
} from "@/features/projects/components/data-sources/formConfig";
import {
   getConnectionDetailsLine,
   getLatestWarning,
   getReadinessStatus
} from "@/features/projects/components/data-sources/presentation";
import { useCatalogProviders } from "@/features/projects/hooks/useCatalogProviders";
import { useCatalogSyncPolling } from "@/features/projects/hooks/useCatalogSyncPolling";
import { useApiErrorHandler } from "@/hooks/useApiErrorHandler";
import { useFileAccessSettings } from "@/hooks/useFileAccessSettings";
import { RouteNames } from "@/types";
import {
   folderContainsManagedStorage,
   parentFolderOf
} from "@/utils/fileAccess";
import {
   CheckCircleOutlined,
   DatabaseOutlined,
   DeleteOutlined,
   EditOutlined,
   KeyOutlined,
   PlusOutlined,
   ReloadOutlined,
   SyncOutlined
} from "@kontext-tech/icons";
import { CatalogService, useProject } from "@kontext-tech/project";
import { useDataService } from "@kontext-tech/app-runtime/hooks";
import { translate, useTranslation } from "@kontext-tech/i18n";
import { useSiteConfigStore } from "@kontext-tech/common";
import type { ApiErrorResult } from "@kontext-tech/common";
import { SiteFeature, type CatalogConnection } from "@kontext-tech/schema";
import { useUiApp } from "@kontext-tech/ui";
import {
   Alert,
   Button,
   Card,
   Col,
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
   Typography
} from "antd";
import { useCallback, useEffect, useMemo, useState } from "react";

const getDeniedPath = (error?: ApiErrorResult): string | null => {
   if (error?.problemType !== "PathAccessDenied") {
      return null;
   }
   const path = error.details?.["path"];
   return typeof path === "string" && path.length > 0 ? path : null;
};

const ProjectCatalogsPage = () => {
   const { currentProject } = useProject();
   const currentProjectId = currentProject?.id;
   const apiErrorHandler = useApiErrorHandler();
   const catalogService = useDataService(CatalogService, apiErrorHandler);
   const { t } = useTranslation("projects");
   const { message, modal } = useUiApp();
   const [form] = Form.useForm<CatalogFormValues>();
   const siteConfig = useSiteConfigStore((state) => state.siteConfig);
   const isLocalMode =
      siteConfig?.features?.includes(SiteFeature.LOCAL_MODE) ?? false;
   const { settings: fileAccessSettings, addAllowedPath } =
      useFileAccessSettings({ enabled: isLocalMode });
   const [pathDenied, setPathDenied] = useState<{
      deniedPath: string;
      folder: string;
   } | null>(null);

   const providersQuery = useCatalogProviders(currentProjectId);
   const providers = useMemo(
      () => providersQuery.data ?? [],
      [providersQuery.data]
   );
   const [connections, setConnections] = useState<CatalogConnection[]>([]);
   const [isConnectionsLoading, setIsConnectionsLoading] = useState(true);
   const [pageError, setPageError] = useState<string | null>(null);
   const isLoading = isConnectionsLoading || providersQuery.isLoading;
   const effectivePageError =
      pageError ??
      (providersQuery.error instanceof Error
         ? providersQuery.error.message
         : providersQuery.isError
           ? t("dataSources.errors.load")
           : null);
   const [isModalOpen, setIsModalOpen] = useState(false);
   const [editingConnection, setEditingConnection] =
      useState<CatalogConnection | null>(null);
   const [submitting, setSubmitting] = useState(false);
   const [activeProviderKind, setActiveProviderKind] = useState("all");
   const [activeConnectionId, setActiveConnectionId] = useState<string | null>(
      null
   );
   const [modalProviderKind, setModalProviderKind] = useState<string>("");

   const watchedValues = Form.useWatch([], form);
   const selectedProvider = useMemo(
      () =>
         providers.find(
            (provider) => provider.providerKind === modalProviderKind
         ),
      [modalProviderKind, providers]
   );
   const createableProviders = useMemo(
      () =>
         providers.filter((provider) => provider.connectionKind !== "internal"),
      [providers]
   );
   const formProvider =
      selectedProvider ||
      createableProviders.find(
         (provider) => provider.providerKind === modalProviderKind
      );
   const formFields = getProviderFields(formProvider?.providerKind);
   const hasCredentialStep = Boolean(
      formProvider?.authTypes.some((value) => value !== "none")
   );
   const hasPendingSecretValue = Boolean(watchedValues?.secretValue?.trim());
   const hasConfiguredSecret = Boolean(
      hasPendingSecretValue ||
      editingConnection?.secretConfigured ||
      editingConnection?.secretRef
   );
   const providerTabs = useMemo(
      () => [
         {
            key: "all",
            label: t("dataSources.tabs.all", {
               count: connections.length
            })
         },
         ...providers.map((provider) => ({
            key: provider.providerKind,
            label: t("dataSources.tabs.provider", {
               provider: provider.displayName,
               count: connections.filter(
                  (connection) =>
                     connection.providerKind === provider.providerKind
               ).length
            })
         }))
      ],
      [connections, providers, t]
   );
   const effectiveActiveProviderKind =
      activeProviderKind === "all" ||
      providers.some((provider) => provider.providerKind === activeProviderKind)
         ? activeProviderKind
         : "all";
   const visibleConnections = useMemo(() => {
      if (effectiveActiveProviderKind === "all") {
         return connections;
      }

      return connections.filter(
         (connection) => connection.providerKind === effectiveActiveProviderKind
      );
   }, [connections, effectiveActiveProviderKind]);

   const loadCatalogData = useCallback(async () => {
      if (!currentProjectId) {
         return;
      }

      setIsConnectionsLoading(true);
      setPageError(null);

      const connectionsResult =
         await catalogService.listConnections(currentProjectId);

      if (connectionsResult.succeed && connectionsResult.data) {
         setConnections(connectionsResult.data);
      } else {
         setConnections([]);
         setPageError(
            connectionsResult.error?.title ||
               translate("projects", "dataSources.errors.load")
         );
      }

      setIsConnectionsLoading(false);
   }, [catalogService, currentProjectId]);

   useEffect(() => {
      const timeoutId = window.setTimeout(() => {
         void loadCatalogData();
      }, 0);

      return () => window.clearTimeout(timeoutId);
   }, [loadCatalogData]);

   useCatalogSyncPolling(connections, loadCatalogData);

   const openCreateModal = () => {
      const defaultProvider = createableProviders[0];
      form.setFieldsValue(getFormValues(defaultProvider));
      setModalProviderKind(defaultProvider?.providerKind || "");
      setEditingConnection(null);
      setPathDenied(null);
      setIsModalOpen(true);
   };

   const openEditModal = (connection: CatalogConnection) => {
      const provider = providers.find(
         (item) => item.providerKind === connection.providerKind
      );
      form.setFieldsValue(getFormValues(provider, connection));
      setModalProviderKind(connection.providerKind);
      setEditingConnection(connection);
      setPathDenied(null);
      setIsModalOpen(true);
   };

   const closeModal = () => {
      setIsModalOpen(false);
      setModalProviderKind("");
      setEditingConnection(null);
      setPathDenied(null);
      form.resetFields();
   };

   const handleProviderChange = (providerKind: string) => {
      const provider = providers.find(
         (item) => item.providerKind === providerKind
      );
      const currentValues = form.getFieldsValue();
      setModalProviderKind(providerKind);
      setPathDenied(null);
      form.setFieldsValue({
         ...getFormValues(provider),
         displayName: currentValues.displayName || provider?.displayName || "",
         description: currentValues.description,
         enabled: currentValues.enabled ?? true,
         secretRef: undefined,
         secretValue: undefined
      });
   };

   const handleSubmit = async () => {
      if (!currentProject?.id || !selectedProvider) {
         return;
      }

      let values: CatalogFormValues;

      try {
         const validatedValues = await form.validateFields();
         values = {
            ...form.getFieldsValue(true),
            ...validatedValues
         } as CatalogFormValues;
      } catch {
         return;
      }

      setSubmitting(true);

      try {
         const request = buildConnectionRequest(values, selectedProvider);
         const result = editingConnection?.id
            ? await catalogService.updateConnection(
                 currentProject.id,
                 editingConnection.id,
                 request
              )
            : await catalogService.createConnection(currentProject.id, request);

         if (!result.succeed) {
            const deniedPath = getDeniedPath(result.error);
            if (deniedPath && isLocalMode) {
               setPathDenied({
                  deniedPath,
                  folder: parentFolderOf(deniedPath)
               });
               return;
            }
            message.error(
               result.error?.messages?.[0] ||
                  result.error?.title ||
                  t("dataSources.errors.save")
            );
            return;
         }

         message.success(
            selectedProvider.connectionKind === "external"
               ? t("dataSources.toasts.savedExternal")
               : editingConnection
                 ? t("dataSources.toasts.updated")
                 : t("dataSources.toasts.created")
         );
         closeModal();
         await loadCatalogData();
      } catch {
         message.error(t("dataSources.errors.save"));
      } finally {
         setSubmitting(false);
      }
   };

   const grantPath = async (path: string): Promise<boolean> => {
      try {
         await addAllowedPath(path);
         return true;
      } catch (error) {
         message.error(
            error instanceof Error
               ? error.message
               : t("dataSources.errors.grantAccess")
         );
         return false;
      }
   };

   const confirmAndGrantPath = (
      grantedPath: string,
      onGranted: () => void | Promise<void>
   ) => {
      const run = async () => {
         if (!(await grantPath(grantedPath))) {
            return;
         }
         message.success(
            t("dataSources.toasts.accessGranted", { path: grantedPath })
         );
         await onGranted();
      };

      if (
         folderContainsManagedStorage(
            grantedPath,
            fileAccessSettings?.storageRoot ?? ""
         )
      ) {
         modal.confirm({
            title: t("dataSources.managedStorageConfirm.title"),
            content: t("dataSources.managedStorageConfirm.content", {
               path: grantedPath
            }),
            okText: t("dataSources.managedStorageConfirm.ok"),
            okButtonProps: { danger: true },
            onOk: run
         });
         return;
      }

      void run();
   };

   const handleGrantDeniedPath = (grantedPath: string) => {
      if (!pathDenied) {
         return;
      }
      confirmAndGrantPath(grantedPath, async () => {
         setPathDenied(null);
         await handleSubmit();
      });
   };

   const withConnectionAction = async (
      connectionId: string,
      action: () => Promise<boolean>,
      finallyMessage?: string
   ) => {
      setActiveConnectionId(connectionId);
      try {
         const success = await action();
         if (success && finallyMessage) {
            message.success(finallyMessage);
         }
         if (success) {
            await loadCatalogData();
         }
      } finally {
         setActiveConnectionId(null);
      }
   };

   const handleValidate = async (connection: CatalogConnection) => {
      if (!currentProject?.id || !connection.id) {
         return;
      }

      await withConnectionAction(connection.id, async () => {
         const result = await catalogService.validateConnection(
            currentProject.id,
            connection.id!
         );
         if (!result.succeed || !result.data) {
            const deniedPath = getDeniedPath(result.error);
            if (deniedPath && isLocalMode) {
               confirmAndGrantPath(deniedPath, () =>
                  handleValidate(connection)
               );
               return false;
            }
            message.error(
               result.error?.messages?.[0] ||
                  result.error?.title ||
                  t("dataSources.errors.validate")
            );
            return false;
         }

         const validation = result.data;
         message.info(
            validation.message ||
               validation.errorMessage ||
               t("dataSources.toasts.validationStatus", {
                  status: validation.status
               })
         );
         return true;
      });
   };

   const handleSync = async (connection: CatalogConnection) => {
      if (!currentProject?.id || !connection.id) {
         return;
      }

      await withConnectionAction(connection.id, async () => {
         const result = await catalogService.syncConnection(
            currentProject.id,
            connection.id!
         );
         if (!result.succeed || !result.data) {
            const deniedPath = getDeniedPath(result.error);
            if (deniedPath && isLocalMode) {
               confirmAndGrantPath(deniedPath, () => handleSync(connection));
               return false;
            }
            message.error(
               result.error?.messages?.[0] ||
                  result.error?.title ||
                  t("dataSources.errors.sync")
            );
            return false;
         }

         message.info(
            t("dataSources.toasts.syncStatus", {
               status: result.data.status,
               count: result.data.entityCount
            })
         );
         return true;
      });
   };

   const handleDelete = (connection: CatalogConnection) => {
      if (!currentProject?.id || !connection.id) {
         return;
      }

      modal.confirm({
         title: t("dataSources.deleteConfirm.title", {
            name: connection.displayName
         }),
         content: t("dataSources.deleteConfirm.content"),
         okText: t("common:actions.delete"),
         okButtonProps: {
            danger: true
         },
         onOk: async () => {
            await withConnectionAction(
               connection.id!,
               async () => {
                  const result = await catalogService.deleteConnection(
                     currentProject.id,
                     connection.id!
                  );
                  if (!result.succeed) {
                     message.error(
                        result.error?.title || t("dataSources.errors.delete")
                     );
                     return false;
                  }
                  return true;
               },
               t("dataSources.toasts.deleted")
            );
         }
      });
   };

   if (!currentProject) {
      return null;
   }
   const isEditingManagedConnection =
      editingConnection?.connectionKind === "internal";

   return (
      <PageContainer
         key={`project-catalogs-${currentProject.id}`}
         title={t("dataSources.title")}
         description={t("dataSources.description")}
         routeName={RouteNames.PROJECT_CATALOGS}
         project={currentProject}
         actions={
            <Space wrap>
               <Button
                  icon={<ReloadOutlined />}
                  onClick={() => {
                     void loadCatalogData();
                  }}
                  loading={isLoading}
               >
                  {t("common:actions.refresh")}
               </Button>
               <Button
                  type="primary"
                  icon={<PlusOutlined />}
                  onClick={openCreateModal}
                  disabled={createableProviders.length === 0}
               >
                  {t("dataSources.new")}
               </Button>
            </Space>
         }
         subContent={
            <Typography.Paragraph
               type="secondary"
               style={{ marginBottom: 0, maxWidth: 760 }}
            >
               {t("dataSources.subtitle")}
            </Typography.Paragraph>
         }
      >
         <Space orientation="vertical" size="large" style={{ width: "100%" }}>
            {effectivePageError && (
               <Alert
                  type="warning"
                  showIcon
                  title={t("dataSources.partialUnavailable")}
                  description={effectivePageError}
               />
            )}

            {providers.length > 0 ? (
               <Tabs
                  type="line"
                  activeKey={effectiveActiveProviderKind}
                  onChange={setActiveProviderKind}
                  items={providerTabs}
               />
            ) : (
               <Alert
                  type="info"
                  showIcon
                  title={t("dataSources.noProviders")}
                  description={t("dataSources.noProvidersDescription")}
               />
            )}

            {connections.length === 0 && !isLoading ? (
               <Card>
                  <Empty
                     image={Empty.PRESENTED_IMAGE_SIMPLE}
                     description={t("dataSources.empty")}
                  >
                     <Button type="primary" onClick={openCreateModal}>
                        {t("dataSources.createFirst")}
                     </Button>
                  </Empty>
               </Card>
            ) : visibleConnections.length === 0 && !isLoading ? (
               <Card>
                  <Empty
                     image={Empty.PRESENTED_IMAGE_SIMPLE}
                     description={t("dataSources.emptyForProvider")}
                  />
               </Card>
            ) : (
               <Row gutter={[16, 16]}>
                  {visibleConnections.map((connection) => {
                     const provider = providers.find(
                        (item) => item.providerKind === connection.providerKind
                     );
                     const isBusy = activeConnectionId === connection.id;
                     const isManaged = connection.connectionKind === "internal";
                     const readinessStatus = getReadinessStatus(connection);
                     const latestWarning = getLatestWarning(connection);

                     return (
                        <Col
                           xs={24}
                           xl={12}
                           key={connection.id || connection.displayName}
                        >
                           <Card
                              size="small"
                              style={{ height: "100%" }}
                              styles={{ body: { padding: 16 } }}
                           >
                              <Space
                                 orientation="vertical"
                                 size="small"
                                 style={{ width: "100%" }}
                              >
                                 <Flex
                                    align="flex-start"
                                    justify="space-between"
                                    gap="middle"
                                 >
                                    <Flex align="flex-start" gap="small">
                                       <DatabaseOutlined />
                                       <Flex vertical gap={2}>
                                          <Typography.Text strong>
                                             {connection.displayName}
                                          </Typography.Text>
                                          <Typography.Text type="secondary">
                                             {provider?.displayName ||
                                                connection.providerKind}
                                          </Typography.Text>
                                       </Flex>
                                    </Flex>
                                    <Tag color={readinessStatus.color}>
                                       {readinessStatus.label}
                                    </Tag>
                                 </Flex>

                                 <Typography.Text type="secondary">
                                    {getConnectionDetailsLine(connection)}
                                 </Typography.Text>

                                 {latestWarning && (
                                    <Alert
                                       type="warning"
                                       showIcon
                                       title={t("dataSources.latestIssue")}
                                       description={latestWarning}
                                    />
                                 )}

                                 <Flex gap="small" wrap>
                                    <Button
                                       icon={<CheckCircleOutlined />}
                                       onClick={() => {
                                          void handleValidate(connection);
                                       }}
                                       loading={isBusy}
                                    >
                                       {t("dataSources.validate")}
                                    </Button>
                                    <Button
                                       icon={<SyncOutlined />}
                                       onClick={() => {
                                          void handleSync(connection);
                                       }}
                                       loading={isBusy}
                                    >
                                       {t("dataSources.syncNow")}
                                    </Button>
                                    {!isManaged && (
                                       <Button
                                          icon={<EditOutlined />}
                                          onClick={() =>
                                             openEditModal(connection)
                                          }
                                       >
                                          {t("common:actions.edit")}
                                       </Button>
                                    )}
                                    {!isManaged && (
                                       <Button
                                          danger
                                          icon={<DeleteOutlined />}
                                          onClick={() =>
                                             handleDelete(connection)
                                          }
                                       >
                                          {t("common:actions.delete")}
                                       </Button>
                                    )}
                                 </Flex>
                              </Space>
                           </Card>
                        </Col>
                     );
                  })}
               </Row>
            )}
         </Space>

         <Modal
            title={
               editingConnection
                  ? t("dataSources.modal.editTitle")
                  : t("dataSources.modal.newTitle")
            }
            open={isModalOpen}
            onCancel={closeModal}
            width={720}
            footer={
               <Flex justify="space-between" gap="small">
                  <Button onClick={closeModal}>
                     {t("common:actions.cancel")}
                  </Button>
                  <Button
                     type="primary"
                     loading={submitting}
                     onClick={() => {
                        void handleSubmit();
                     }}
                  >
                     {editingConnection
                        ? t("form.saveChanges")
                        : t("dataSources.modal.createButton")}
                  </Button>
               </Flex>
            }
            destroyOnHidden
         >
            {pathDenied && (
               <Alert
                  type="error"
                  showIcon
                  style={{ marginBottom: 16 }}
                  title={t("dataSources.pathDenied.title")}
                  description={
                     <Flex vertical gap="small" align="flex-start">
                        <Typography.Text>
                           <Typography.Text code>
                              {pathDenied.deniedPath}
                           </Typography.Text>{" "}
                           {t("dataSources.pathDenied.outside")}
                        </Typography.Text>
                        <Flex gap="small" wrap>
                           <Button
                              size="small"
                              type="primary"
                              icon={<KeyOutlined />}
                              onClick={() =>
                                 handleGrantDeniedPath(pathDenied.deniedPath)
                              }
                           >
                              {t("dataSources.pathDenied.allowFile")}
                           </Button>
                           {pathDenied.folder !== pathDenied.deniedPath && (
                              <Button
                                 size="small"
                                 onClick={() =>
                                    handleGrantDeniedPath(pathDenied.folder)
                                 }
                              >
                                 {t("dataSources.pathDenied.allowFolder", {
                                    folder: pathDenied.folder
                                 })}
                              </Button>
                           )}
                        </Flex>
                     </Flex>
                  }
               />
            )}
            <Form
               form={form}
               layout="vertical"
               initialValues={{ enabled: true }}
            >
               <Space
                  orientation="vertical"
                  size="middle"
                  style={{ width: "100%" }}
               >
                  {!editingConnection && (
                     <Form.Item
                        label={t("dataSources.form.provider")}
                        name="providerKind"
                        rules={[
                           {
                              required: true,
                              message: t("dataSources.form.selectProvider")
                           }
                        ]}
                     >
                        <Select
                           options={createableProviders.map((provider) => ({
                              label: provider.displayName,
                              value: provider.providerKind
                           }))}
                           onChange={handleProviderChange}
                        />
                     </Form.Item>
                  )}

                  <Space
                     orientation="vertical"
                     size="small"
                     style={{ width: "100%" }}
                  >
                     <Row gutter={[12, 0]}>
                        <Col span={18}>
                           <Form.Item
                              label={t("dataSources.form.displayName")}
                              name="displayName"
                              style={{ marginBottom: 12 }}
                              rules={[
                                 {
                                    required: true,
                                    message: t(
                                       "dataSources.form.displayNameRequired"
                                    )
                                 }
                              ]}
                           >
                              <Input disabled={isEditingManagedConnection} />
                           </Form.Item>
                        </Col>
                        <Col span={6}>
                           <Form.Item
                              label={t("dataSources.form.enabled")}
                              name="enabled"
                              valuePropName="checked"
                              style={{ marginBottom: 12 }}
                           >
                              <Switch disabled={isEditingManagedConnection} />
                           </Form.Item>
                        </Col>
                        <Col span={24}>
                           <Form.Item
                              label={t("dataSources.form.description")}
                              name="description"
                              style={{ marginBottom: 12 }}
                           >
                              <Input.TextArea
                                 rows={2}
                                 disabled={isEditingManagedConnection}
                              />
                           </Form.Item>
                        </Col>
                     </Row>

                     <ConnectionSettingsFields
                        fields={formFields}
                        disabled={isEditingManagedConnection}
                     />
                  </Space>

                  {hasCredentialStep && formProvider && (
                     <Space
                        orientation="vertical"
                        size="small"
                        style={{ width: "100%" }}
                     >
                        <Form.Item
                           label={t("dataSources.form.authentication")}
                           name="authType"
                           style={{ marginBottom: 12 }}
                        >
                           <Select
                              disabled={isEditingManagedConnection}
                              options={formProvider.authTypes.map((value) => ({
                                 label: getAuthTypeLabel(value),
                                 value
                              }))}
                           />
                        </Form.Item>

                        {editingConnection && (
                           <Alert
                              type={hasConfiguredSecret ? "info" : "warning"}
                              showIcon
                              title={
                                 hasPendingSecretValue
                                    ? t("dataSources.secret.titleReplacing")
                                    : hasConfiguredSecret
                                      ? t("dataSources.secret.titleStored")
                                      : t("dataSources.secret.titleMissing")
                              }
                              description={
                                 hasPendingSecretValue
                                    ? t(
                                         "dataSources.secret.descriptionReplacing"
                                      )
                                    : hasConfiguredSecret
                                      ? t(
                                           "dataSources.secret.descriptionStored"
                                        )
                                      : t(
                                           "dataSources.secret.descriptionMissing"
                                        )
                              }
                           />
                        )}

                        <Row gutter={[12, 0]}>
                           <Col span={12}>
                              <Form.Item
                                 label={t("dataSources.form.secretValue")}
                                 name="secretValue"
                                 style={{ marginBottom: 12 }}
                                 extra={
                                    hasConfiguredSecret &&
                                    !hasPendingSecretValue
                                       ? t("dataSources.form.secretValueKeep")
                                       : t(
                                            "dataSources.form.secretValueProvide"
                                         )
                                 }
                              >
                                 <Input.Password
                                    disabled={isEditingManagedConnection}
                                 />
                              </Form.Item>
                           </Col>

                           <Col span={12}>
                              <Form.Item
                                 label={t("dataSources.form.secretReference")}
                                 name="secretRef"
                                 style={{ marginBottom: 12 }}
                                 extra={t(
                                    "dataSources.form.secretReferenceHelp"
                                 )}
                              >
                                 <Input disabled={isEditingManagedConnection} />
                              </Form.Item>
                           </Col>
                        </Row>
                     </Space>
                  )}
               </Space>
            </Form>
         </Modal>
      </PageContainer>
   );
};

export default ProjectCatalogsPage;
