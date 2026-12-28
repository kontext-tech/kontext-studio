import { useFileWorkflow } from "@kontext-tech/file";
import { useTranslation } from "@kontext-tech/i18n";
import type { FileModel } from "@kontext-tech/schema";
import { useUiApp } from "@kontext-tech/ui";
import { Form, Input, Modal } from "antd";
import { useEffect, useState } from "react";
import { NOTEBOOK_FILE_EXTENSION, NOTEBOOK_MIME_TYPE } from "../constants";

export interface CreateNotebookModalProps {
   open: boolean;
   projectId: string;
   defaultName?: string;
   onCancel: () => void;
   onCreated: (file: FileModel) => void;
}

export const CreateNotebookModal = ({
   open,
   projectId,
   defaultName,
   onCancel,
   onCreated
}: CreateNotebookModalProps) => {
   const { t } = useTranslation("notebook");
   const [form] = Form.useForm<{ name: string }>();
   const [loading, setLoading] = useState(false);
   const { message } = useUiApp();
   const { createFile } = useFileWorkflow({ projectId });

   useEffect(() => {
      if (!open) {
         return;
      }

      form.setFieldsValue({
         name:
            defaultName ??
            t("createModal.defaultName", { timestamp: new Date().getTime() })
      });
   }, [defaultName, form, open, t]);

   const handleOk = async () => {
      try {
         const values = await form.validateFields();
         setLoading(true);

         const notebookBaseName = values.name;
         const notebookNameWithExtension = notebookBaseName.endsWith(
            NOTEBOOK_FILE_EXTENSION
         )
            ? notebookBaseName
            : `${notebookBaseName}${NOTEBOOK_FILE_EXTENSION}`;

         const notebookContent = JSON.stringify({
            id: crypto.randomUUID(),
            title: notebookBaseName,
            created: Date.now(),
            modified: Date.now(),
            blocks: []
         });

         const createResult = await createFile({
            projectId,
            name: notebookNameWithExtension,
            file: new File([notebookContent], notebookNameWithExtension, {
               type: NOTEBOOK_MIME_TYPE
            })
         });

         if (createResult.success && createResult.file) {
            message.success(t("createModal.success"));
            onCreated(createResult.file);
            form.resetFields();
         } else {
            message.error(
               createResult.error?.messages?.join(" ") ||
                  t("createModal.failed")
            );
         }
      } catch (error) {
         console.error("Error creating notebook:", error);
      } finally {
         setLoading(false);
      }
   };

   return (
      <Modal
         title={t("createModal.title")}
         open={open}
         onOk={handleOk}
         onCancel={onCancel}
         confirmLoading={loading}
         destroyOnHidden
         okText={t("createModal.okText")}
      >
         <Form form={form} layout="vertical" preserve={false}>
            <Form.Item
               name="name"
               label={t("createModal.nameLabel")}
               rules={[
                  { required: true, message: t("createModal.nameRequired") }
               ]}
            >
               <Input
                  placeholder={t("createModal.namePlaceholder")}
                  autoFocus
               />
            </Form.Item>
         </Form>
      </Modal>
   );
};
