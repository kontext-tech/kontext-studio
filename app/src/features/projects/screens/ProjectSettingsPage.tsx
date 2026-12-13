import PageContainer from "@/components/layout/SeoPageContainer";
import { useApiErrorHandler } from "@/hooks/useApiErrorHandler";
import { useUiFeedback } from "@kontext-tech/ui";
import { useProject } from "@kontext-tech/project";
import { ProjectDetailsForm } from "@kontext-tech/project";
import { useUser } from "@kontext-tech/identity";
import { RouteNames } from "@/types";
import type { ProjectModel } from "@kontext-tech/schema";
import { Col, Row } from "antd";

/**
 * Project settings page that allows project owners and administrators
 * to manage project details and other settings.
 */
const ProjectSettingsPage = () => {
   const { currentProject, setCurrentProject } = useProject();
   const apiErrorHandler = useApiErrorHandler();
   const ui = useUiFeedback();

   const { user } = useUser();

   if (!currentProject) return null;

   // Handle project update from the details component
   const handleProjectUpdated = (updatedProject: ProjectModel) => {
      setCurrentProject(updatedProject);
   };

   return (
      <PageContainer
         key={`project-settings-${currentProject.id}`}
         title="Project Settings"
         description={`Manage settings for ${currentProject.projectName}.`}
         routeName={RouteNames.PROJECT_SETTINGS}
         project={currentProject}
         type="project"
         showPageTitle={true}
      >
         <Row gutter={[24, 24]}>
            <Col xs={24} sm={24} md={20} lg={16} xl={14}>
               <ProjectDetailsForm
                  project={currentProject}
                  onProjectUpdated={handleProjectUpdated}
                  errorHandler={apiErrorHandler}
                  ui={ui}
                  modifiedByUserId={user?.id}
               />
            </Col>
         </Row>
      </PageContainer>
   );
};

export default ProjectSettingsPage;
