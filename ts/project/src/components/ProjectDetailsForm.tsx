import type { ApiErrorResult } from "@kontext-tech/common";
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
         ui?.error("Project not found");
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
         ui?.success("Project settings updated successfully");
         onProjectUpdated({
            ...project,
            projectName: updateModel.projectName,
            projectDescription: updateModel.projectDescription
         } as ProjectModel);
      } else {
         ui?.error(response.error?.title || "Failed to update project");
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
            label="Project Name"
            name="projectName"
            rules={[
               {
                  required: true,
                  message: "Please enter the project name"
               },
               {
                  max: 100,
                  message: "Project name cannot exceed 100 characters"
               }
            ]}
         >
            <Input />
         </Form.Item>

         <Form.Item
            label="Project Description"
            name="projectDescription"
            rules={[
               {
                  max: 500,
                  message: "Description cannot exceed 500 characters"
               }
            ]}
         >
            <TextArea
               rows={4}
               placeholder="Enter a description for your project"
               style={{ borderRadius: "8px" }}
            />
         </Form.Item>

         <Flex justify="end" gap="small">
            {onCancel && <Button onClick={onCancel}>Cancel</Button>}
            <Button type="primary" htmlType="submit" loading={isSaving}>
               Save Changes
            </Button>
         </Flex>
      </Form>
   );
};
