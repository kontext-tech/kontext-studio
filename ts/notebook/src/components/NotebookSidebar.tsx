import { normalizeTag, validateTagFormat } from "@kontext-tech/common";
import { translate, useTranslation } from "@kontext-tech/i18n";
import type { NotebookMetadata } from "@notebook/types/notebook";
import { Form, Input, Select, Space, Typography } from "antd";
import React from "react";

const { Text, Title } = Typography;

interface NotebookSidebarProps {
   metadata: NotebookMetadata;
   onMetadataChange?: (metadata: NotebookMetadata) => void;
   readonly?: boolean;
}

const validateTags = (_: unknown, value: string[]) => {
   if (!value) return Promise.resolve();

   const invalidTags = value.filter((tag) => !validateTagFormat(tag));
   if (invalidTags.length > 0) {
      return Promise.reject(translate("notebook", "sidebar.tagsInvalid"));
   }
   return Promise.resolve();
};

const NotebookSidebar: React.FC<NotebookSidebarProps> = ({
   metadata,
   onMetadataChange,
   readonly = false
}) => {
   const { t } = useTranslation("notebook");
   const [form] = Form.useForm();

   React.useEffect(() => {
      form.setFieldsValue({
         tags: metadata.tags,
         description: metadata.description
      });
   }, [form, metadata]);

   const handleValuesChange = (changedValues: Partial<NotebookMetadata>) => {
      onMetadataChange?.({ ...metadata, ...changedValues });
   };

   return (
      <Form
         form={form}
         layout="vertical"
         initialValues={{
            tags: metadata.tags,
            description: metadata.description
         }}
         onValuesChange={handleValuesChange}
         style={{
            height: "100%",
            overflowY: "auto"
         }}
      >
         <Space orientation="vertical" style={{ width: "100%" }} size="middle">
            <div>
               <Title level={5} style={{ margin: "0 0 8px 0" }}>
                  {t("sidebar.metadataTitle")}
               </Title>
               <Text type="secondary" style={{ fontSize: "12px" }}>
                  {t("sidebar.metadataDescription")}
               </Text>
            </div>
            <Form.Item
               label={t("sidebar.tags")}
               name="tags"
               rules={[
                  {
                     validator: validateTags,
                     validateTrigger: ["onChange", "onBlur"]
                  }
               ]}
               normalize={(values: string[]) => values.map(normalizeTag)}
            >
               <Select
                  mode="tags"
                  placeholder={t("sidebar.tagsPlaceholder")}
                  onKeyDown={(e: React.KeyboardEvent) => {
                     if (
                        e.key === "Space" &&
                        (e.target as HTMLInputElement).value === ""
                     ) {
                        e.preventDefault();
                     }
                  }}
                  tokenSeparators={[","]}
                  disabled={readonly}
               />
            </Form.Item>
            <Form.Item
               label={t("sidebar.description")}
               name="description"
               rules={[
                  {
                     max: 1000,
                     message: t("sidebar.descriptionMax")
                  }
               ]}
            >
               <Input.TextArea
                  placeholder={t("sidebar.descriptionPlaceholder")}
                  autoSize={{ minRows: 3, maxRows: 6 }}
                  showCount
                  maxLength={1000}
                  disabled={readonly}
               />
            </Form.Item>
         </Space>
      </Form>
   );
};

export default NotebookSidebar;
