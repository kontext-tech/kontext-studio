import { MessageOutlined, SettingOutlined } from "@kontext-tech/icons";
import { useTranslation } from "@kontext-tech/i18n";
import { ProjectFeature, type ProjectModel } from "@kontext-tech/schema";
import { Button, Tooltip, Typography, theme } from "antd";
import dayjs from "dayjs";
import relativeTime from "dayjs/plugin/relativeTime";
import React from "react";

dayjs.extend(relativeTime);

export interface HomeProjectCardProps {
   project: ProjectModel;
   onOpenProject: (project: ProjectModel) => void;
   onOpenChat?: (project: ProjectModel) => void;
   onOpenSettings?: (project: ProjectModel) => void;
}

const getInitials = (name: string) => {
   const parts = name.trim().split(/\s+/).filter(Boolean);
   if (parts.length === 0) {
      return "P";
   }

   return parts
      .slice(0, 2)
      .map((part) => part[0]?.toUpperCase() ?? "")
      .join("");
};

export const HomeProjectCard: React.FC<HomeProjectCardProps> = ({
   project,
   onOpenProject,
   onOpenChat,
   onOpenSettings
}) => {
   const { token } = theme.useToken();
   const { t } = useTranslation("home");
   const isChatEnabled = project.configuration?.features?.includes(
      ProjectFeature.Chat
   );
   const modifiedLabel = project.dateModified
      ? t("card.edited", { time: dayjs(project.dateModified).fromNow() })
      : project.dateCreated
        ? t("card.created", { time: dayjs(project.dateCreated).fromNow() })
        : "";

   const openChat = (event: React.MouseEvent) => {
      event.stopPropagation();
      if (isChatEnabled && onOpenChat) {
         onOpenChat(project);
      } else {
         onOpenProject(project);
      }
   };

   return (
      <article
         className="home-project-card"
         role="button"
         tabIndex={0}
         aria-label={t("card.openProjectAria", {
            name: project.projectName
         })}
         onClick={() => onOpenProject(project)}
         onKeyDown={(event) => {
            if (event.key === "Enter" || event.key === " ") {
               event.preventDefault();
               onOpenProject(project);
            }
         }}
      >
         <div className="home-project-card__top">
            <span className="home-project-mark" aria-hidden="true">
               {getInitials(project.projectName)}
            </span>
            {onOpenSettings && (
               <Tooltip title={t("card.projectSettings")}>
                  <Button
                     type="text"
                     size="small"
                     className="home-project-card__icon"
                     icon={<SettingOutlined />}
                     aria-label={t("card.settingsForAria", {
                        name: project.projectName
                     })}
                     onClick={(event) => {
                        event.stopPropagation();
                        onOpenSettings(project);
                     }}
                  />
               </Tooltip>
            )}
         </div>

         <div className="home-project-card__body">
            <Typography.Text
               strong
               ellipsis={{ tooltip: project.projectName }}
               className="home-project-card__title"
            >
               {project.projectName}
            </Typography.Text>
            <Typography.Paragraph
               type="secondary"
               ellipsis={{
                  rows: 2,
                  tooltip: project.projectDescription || undefined
               }}
               className="home-project-card__description"
            >
               {project.projectDescription || t("card.noDescription")}
            </Typography.Paragraph>
         </div>

         <div className="home-project-card__footer">
            <Button
               type="primary"
               size="small"
               icon={<MessageOutlined />}
               onClick={openChat}
            >
               {isChatEnabled ? t("card.openChat") : t("card.openProject")}
            </Button>
            {modifiedLabel && (
               <span
                  className="home-project-card__meta"
                  style={{ color: token.colorTextTertiary }}
               >
                  {modifiedLabel}
               </span>
            )}
         </div>
      </article>
   );
};

export default HomeProjectCard;
