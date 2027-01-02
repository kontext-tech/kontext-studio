import ConnectionSettingsFields from "@/features/projects/components/catalogs/ConnectionSettingsFields";
import {
   getAuthTypeLabel,
   type CatalogFormValues,
   type ConfigFieldDefinition
} from "@/features/projects/components/catalogs/catalogConnectionForm";
import { KeyOutlined } from "@kontext-tech/icons";
import { useTranslation } from "@kontext-tech/i18n";
import type {
   CatalogConnection,
   CatalogProviderDefinition
} from "@kontext-tech/schema";
import {
   Alert,
   Button,
   Col,
   Flex,
   Form,
   Input,
   Modal,
   Row,
   Select,
   Space,
   Switch,
   Typography
} from "antd";
import type { FormInstance } from "antd";
import type React from "react";

export interface CatalogConnectionModalProps {
   open: boolean;
   editingConnection: CatalogConnection | null;
   submitting: boolean;
   pathDenied: { deniedPath: string; folder: string } | null;
   form: FormInstance<CatalogFormValues>;
   createableProviders: CatalogProviderDefinition[];
   formProvider: CatalogProviderDefinition | undefined;
   formFields: ConfigFieldDefinition[];
   hasCredentialStep: boolean;
   hasPendingSecretValue: boolean;
   hasConfiguredSecret: boolean;
   isEditingManagedConnection: boolean;
   onCancel: () => void;
   onSubmit: () => void;
   onProviderChange: (providerKind: string) => void;
   onGrantDeniedPath: (grantedPath: string) => void;
}

export const CatalogConnectionModal: React.FC<CatalogConnectionModalProps> = ({
   open,
   editingConnection,
   submitting,
   pathDenied,
   form,
   createableProviders,
   formProvider,
   formFields,
   hasCredentialStep,
   hasPendingSecretValue,
   hasConfiguredSecret,
   isEditingManagedConnection,
   onCancel,
   onSubmit,
   onProviderChange,
   onGrantDeniedPath
}) => {
   const { t } = useTranslation("projects");

   return (
      <Modal
         title={
            editingConnection
               ? t("dataSources.modal.editTitle")
               : t("dataSources.modal.newTitle")
         }
         open={open}
         onCancel={onCancel}
         width={720}
         footer={
            <Flex justify="space-between" gap="small">
               <Button onClick={onCancel}>{t("common:actions.cancel")}</Button>
               <Button
                  type="primary"
                  loading={submitting}
                  onClick={() => {
                     void onSubmit();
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
                              onGrantDeniedPath(pathDenied.deniedPath)
                           }
                        >
                           {t("dataSources.pathDenied.allowFile")}
                        </Button>
                        {pathDenied.folder !== pathDenied.deniedPath && (
                           <Button
                              size="small"
                              onClick={() =>
                                 onGrantDeniedPath(pathDenied.folder)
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
         <Form form={form} layout="vertical" initialValues={{ enabled: true }}>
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
                        onChange={onProviderChange}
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
                                 ? t("dataSources.secret.descriptionReplacing")
                                 : hasConfiguredSecret
                                   ? t("dataSources.secret.descriptionStored")
                                   : t("dataSources.secret.descriptionMissing")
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
                                 hasConfiguredSecret && !hasPendingSecretValue
                                    ? t("dataSources.form.secretValueKeep")
                                    : t("dataSources.form.secretValueProvide")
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
                              extra={t("dataSources.form.secretReferenceHelp")}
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
   );
};
