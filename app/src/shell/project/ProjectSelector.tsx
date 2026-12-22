import ProjectSettingsModal from "@/features/projects/components/ProjectSettingsModal";
import { useApiErrorHandler } from "@/hooks/useApiErrorHandler";
import { useRoute } from "@/hooks/useRoute";
import { ProjectSelectorModal, useProject } from "@kontext-tech/project";
import type { ProjectModel } from "@kontext-tech/schema";
import { useState } from "react";
import { useNavigate } from "react-router-dom";

interface ProjectSelectorProps {
   inSidebar?: boolean;
   collapsed?: boolean;
}

const ProjectSelector = ({
   inSidebar = false,
   collapsed = false
}: ProjectSelectorProps) => {
   const apiErrorHandler = useApiErrorHandler();
   const { currentProject, setCurrentProject } = useProject();
   const navigate = useNavigate();
   const { getProjectChatPath } = useRoute();
   const [settingsProject, setSettingsProject] = useState<ProjectModel | null>(
      null
   );

   const handleSelectProject = (project: ProjectModel) => {
      setCurrentProject(project);
      navigate(getProjectChatPath(project));
   };

   return (
      <>
         <ProjectSelectorModal
            currentProject={currentProject}
            inSidebar={inSidebar}
            collapsed={collapsed}
            errorHandler={apiErrorHandler}
            onSelectProject={handleSelectProject}
            onOpenProject={(project) => navigate(getProjectChatPath(project))}
            onOpenChat={(project) => navigate(getProjectChatPath(project))}
            onOpenSettings={setSettingsProject}
         />
         <ProjectSettingsModal
            open={Boolean(settingsProject)}
            project={settingsProject}
            onClose={() => setSettingsProject(null)}
         />
      </>
   );
};

export default ProjectSelector;
