import { useApiErrorHandler } from "@/hooks/useApiErrorHandler";
import { useTranslation } from "@kontext-tech/i18n";
import { ProjectDetailsForm, useProject } from "@kontext-tech/project";
import type { ProjectModel } from "@kontext-tech/schema";
import { useUiFeedback } from "@kontext-tech/ui";
import { useUser } from "@kontext-tech/identity";
import { Modal } from "antd";

interface ProjectSettingsModalProps {
   open: boolean;
   project?: ProjectModel | null;
   onClose: () => void;
   onProjectUpdated?: (project: ProjectModel) => void;
}

const ProjectSettingsModal = ({
   open,
   project,
   onClose,
   onProjectUpdated
}: ProjectSettingsModalProps) => {
   const { currentProject, setCurrentProject } = useProject();
   const apiErrorHandler = useApiErrorHandler();
   const ui = useUiFeedback();
   const { user } = useUser();
   const { t } = useTranslation("projects");

   return (
      <Modal
         title={t("settings.title")}
         open={open && Boolean(project)}
         onCancel={onClose}
         footer={null}
         width={600}
         destroyOnHidden
      >
         {project && (
            <ProjectDetailsForm
               project={project}
               errorHandler={apiErrorHandler}
               ui={ui}
               modifiedByUserId={user?.id}
               onCancel={onClose}
               onProjectUpdated={(updated) => {
                  if (currentProject?.id === updated.id) {
                     setCurrentProject(updated);
                  }
                  onProjectUpdated?.(updated);
                  onClose();
               }}
            />
         )}
      </Modal>
   );
};

export default ProjectSettingsModal;
