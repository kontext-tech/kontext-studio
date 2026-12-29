import type { ApiErrorResult } from "@kontext-tech/common";
import { useTranslation } from "@kontext-tech/i18n";
import { PlusOutlined } from "@kontext-tech/icons";
import { useService } from "@kontext-tech/app-runtime/hooks";
import type { CreateProjectRequest, ProjectModel } from "@kontext-tech/schema";
import {
   Button,
   Collapse,
   Form,
   Input,
   Modal,
   Space,
   theme,
   Typography
} from "antd";
import React, { useRef, useState } from "react";
import { ProjectService } from "../ProjectService";

const { TextArea } = Input;
const { Text } = Typography;

const toProjectCode = (name: string) =>
   name
      .toLowerCase()
      .replace(/[^a-z0-9\s-]/g, "")
      .replace(/\s+/g, "-")
      .replace(/-+/g, "-")
      .replace(/^-|-$/g, "")
      .slice(0, 64);

export interface ProjectCreateModalProps {
   open: boolean;
   onCancel: () => void;
   onSuccess: (project?: ProjectModel) => void;
   errorHandler?: (error: ApiErrorResult) => Promise<void>;
   notifySuccess?: (content: string) => void;
   notifyError?: (content: string) => void;
}

export const ProjectCreateModal: React.FC<ProjectCreateModalProps> = ({
   open,
   onCancel,
   onSuccess,
   errorHandler,
   notifySuccess,
   notifyError
}) => {
   const [form] = Form.useForm();
   const [loading, setLoading] = useState(false);
   const [showAdvanced, setShowAdvanced] = useState(false);
   const { token } = theme.useToken();
   const { t } = useTranslation("projects");

   const projectService = useRef(
      useService(ProjectService, errorHandler)
   ).current;

   const handleSubmit = async () => {
      try {
         const values = showAdvanced
            ? await form.validateFields()
            : await form.validateFields(["projectName", "projectDescription"]);
         setLoading(true);

         const projectCode = showAdvanced
            ? values.projectCode?.trim() ||
              toProjectCode(values.projectName) ||
              `project-${Date.now().toString(36)}`
            : toProjectCode(values.projectName) ||
              `project-${Date.now().toString(36)}`;

         const projectData: CreateProjectRequest = {
            projectName: values.projectName.trim(),
            projectCode,
            projectDescription: values.projectDescription?.trim() || null,
            accessLevel: "Private"
         };

         const result = await projectService.createProject(projectData);

         if (result.succeed) {
            notifySuccess?.(t("createModal.success"));
            form.resetFields();
            onSuccess(result.data);
         } else if (result.error) {
            notifyError?.(
               result.error.messages?.[0] ?? t("createModal.failed")
            );
         }
      } catch (error) {
         console.error("Form validation error:", error);
      } finally {
         setLoading(false);
      }
   };

   const handleCancel = () => {
      form.resetFields();
      setShowAdvanced(false);
      onCancel();
   };

   const handleAfterOpenChange = (nextOpen: boolean) => {
      if (!nextOpen) return;

      setShowAdvanced(false);
   };

   const handleProjectNameChange = (
      event: React.ChangeEvent<HTMLInputElement>
   ) => {
      form.setFieldValue("projectCode", toProjectCode(event.target.value));
   };

   return (
      <Modal
         title={
            <Space>
               <PlusOutlined style={{ color: token.colorPrimary }} />
               <span>{t("createModal.title")}</span>
            </Space>
         }
         open={open}
         onCancel={handleCancel}
         afterOpenChange={handleAfterOpenChange}
         footer={[
            <Button key="cancel" onClick={handleCancel}>
               {t("common:actions.cancel")}
            </Button>,
            <Button
               key="submit"
               type="primary"
               loading={loading}
               onClick={handleSubmit}
            >
               {t("createModal.createButton")}
            </Button>
         ]}
         destroyOnHidden
         width={600}
      >
         <div style={{ marginTop: token.marginMD }}>
            <Form
               form={form}
               layout="vertical"
               requiredMark={false}
               autoComplete="off"
            >
               <Form.Item
                  name="projectName"
                  label={t("form.projectName")}
                  rules={[
                     {
                        required: true,
                        message: t("form.projectNameRequired")
                     },
                     {
                        max: 1024,
                        message: t("form.projectNameMax1024")
                     }
                  ]}
               >
                  <Input
                     placeholder={t("form.projectNamePlaceholder")}
                     onChange={handleProjectNameChange}
                     maxLength={1024}
                     showCount
                  />
               </Form.Item>

               <Form.Item
                  name="projectDescription"
                  label={t("form.descriptionOptional")}
                  rules={[
                     {
                        max: 2048,
                        message: t("form.descriptionMax2048")
                     }
                  ]}
               >
                  <TextArea
                     placeholder={t("form.descriptionPlaceholder")}
                     rows={4}
                     maxLength={2048}
                     showCount
                  />
               </Form.Item>

               <Collapse
                  ghost
                  size="small"
                  activeKey={showAdvanced ? ["advanced"] : []}
                  onChange={(keys) =>
                     setShowAdvanced(keys.includes("advanced"))
                  }
                  items={[
                     {
                        key: "advanced",
                        label: (
                           <Text type="secondary" style={{ fontSize: "13px" }}>
                              {t("createModal.advanced")}
                           </Text>
                        ),
                        children: (
                           <Form.Item
                              name="projectCode"
                              label={t("form.projectCode")}
                              extra={
                                 <Text
                                    type="secondary"
                                    style={{ fontSize: "12px" }}
                                 >
                                    {t("form.projectCodeHelp")}
                                 </Text>
                              }
                              rules={[
                                 {
                                    max: 64,
                                    message: t("form.projectCodeMax")
                                 },
                                 {
                                    pattern: /^[a-zA-Z0-9-]+$/,
                                    message: t("form.projectCodePattern")
                                 }
                              ]}
                              style={{ marginBottom: 0 }}
                           >
                              <Input
                                 placeholder="project-code"
                                 maxLength={64}
                                 showCount
                              />
                           </Form.Item>
                        )
                     }
                  ]}
               />
            </Form>
         </div>
      </Modal>
   );
};
