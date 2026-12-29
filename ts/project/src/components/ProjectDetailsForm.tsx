import type { ApiErrorResult } from "@kontext-tech/common";
import { useTranslation } from "@kontext-tech/i18n";
import type { UiFeedback } from "@kontext-tech/ui";
import { useService } from "@kontext-tech/app-runtime/hooks";
import type { ProjectModel, UpdateProjectRequest } from "@kontext-tech/schema";
import { Button, Flex, Form, Input } from "antd";
import { useEffect, useState } from "react";
import { ProjectService } from "../ProjectService";

const { TextArea } = Input;

export interface ProjectDetailsFormProps {
   project: ProjectModel;
   onProjectUpdated: (updatedProject: ProjectModel) => void;
   onCancel?: () => void;
   errorHandler?: (error: ApiErrorResult) => Promise<void>;
   ui?: UiFeedback;
   modifiedByUserId?: string;
}

export const ProjectDetailsForm = ({
   project,
   onProjectUpdated,
   onCancel,
   errorHandler,
   ui,
   modifiedByUserId
}: ProjectDetailsFormProps) => {
   const [form] = Form.useForm();
   const [isSaving, setIsSaving] = useState(false);
   const { t } = useTranslation("projects");

   const projectService = useService(ProjectService, errorHandler);

   useEffect(() => {
      form.setFieldsValue({
         projectName: project.projectName,
         projectDescription: project.projectDescription
      });
   }, [project, form]);

   const handleSubmit = async (values: {
      projectName: string;
      projectDescription?: string;
   }) => {
      if (!project?.id) {
         ui?.error(t("details.notFound"));
         return;
      }

      setIsSaving(true);

      const updateModel: UpdateProjectRequest = {
         id: project.id,
         projectName: values.projectName,
         projectDescription: values.projectDescription,
         modifyByUserId: modifiedByUserId
      };

      const response = await projectService.updateProject(
         project.id,
         updateModel
      );

      setIsSaving(false);

      if (response.succeed) {
         ui?.success(t("details.updated"));
         onProjectUpdated({
            ...project,
            projectName: updateModel.projectName,
            projectDescription: updateModel.projectDescription
         } as ProjectModel);
      } else {
         ui?.error(response.error?.title || t("details.updateFailed"));
      }
   };

   return (
      <Form
         form={form}
         layout="vertical"
         onFinish={handleSubmit}
         initialValues={{
            projectName: project.projectName,
            projectDescription: project.projectDescription,
            accessLevel: project.accessLevel
         }}
      >
         <Form.Item
            label={t("form.projectName")}
            name="projectName"
            rules={[
               {
                  required: true,
                  message: t("form.projectNameRequiredForDetails")
               },
               {
                  max: 100,
                  message: t("form.projectNameMax100")
               }
            ]}
         >
            <Input />
         </Form.Item>

         <Form.Item
            label={t("form.projectDescription")}
            name="projectDescription"
            rules={[
               {
                  max: 500,
                  message: t("form.descriptionMax500")
               }
            ]}
         >
            <TextArea
               rows={4}
               placeholder={t("form.descriptionPlaceholderDetails")}
               style={{ borderRadius: "8px" }}
            />
         </Form.Item>

         <Flex justify="end" gap="small">
            {onCancel && (
               <Button onClick={onCancel}>{t("common:actions.cancel")}</Button>
            )}
            <Button type="primary" htmlType="submit" loading={isSaving}>
               {t("form.saveChanges")}
            </Button>
         </Flex>
      </Form>
   );
};
