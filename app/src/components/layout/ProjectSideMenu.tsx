import { usePermissionContext } from "@/context/AppPermissionContext";
import { useRoute } from "@/hooks/useRoute";
import { getProjectMenuItems } from "@/utils/menuUtils";
import { useChatSessionStore } from "@kontext-tech/chat";
import { useTranslation } from "@kontext-tech/i18n";
import { useProject } from "@kontext-tech/project";
import type { ProjectModel } from "@kontext-tech/schema";
import { Flex, theme } from "antd";
import { useEffect, useMemo } from "react";
import { useNavigate, useParams } from "react-router-dom";
import SideMenu from "./SideMenu";

interface ProjectSideMenuProps {
   collapsed: boolean;
   isDarkMode: boolean;
}

const ProjectSideMenuContent = ({
   project,
   collapsed,
   isDarkMode,
   isProjectLoading
}: {
   project: ProjectModel;
   collapsed: boolean;
   isDarkMode: boolean;
   isProjectLoading: boolean;
}) => {
   const navigate = useNavigate();
   const { token } = theme.useToken();
   const { t } = useTranslation("shell");
   const { chatSessionId } = useParams();
   const { currentRoute } = useRoute();
   const { hasRoutePermission } = usePermissionContext();

   const recentSessions = useChatSessionStore((state) => state.recentSessions);
   const chatService = useChatSessionStore((state) => state.chatService);
   const fetchRecentSessions = useChatSessionStore(
      (state) => state.fetchRecentSessions
   );

   // Fetch recent sessions once the project store has its chat service ready
   // (the ChatSessionStoreProvider owns service initialization).
   useEffect(() => {
      if (chatService) {
         void fetchRecentSessions(true); // Always mySessionsOnly = true
      }
   }, [chatService, fetchRecentSessions]);

   const { topItems, historyItems } = useMemo(() => {
      // Create routing context for permission checks
      const routingContext = {
         project
      };

      // Get structured items from utility
      return getProjectMenuItems(
         project,
         navigate,
         hasRoutePermission,
         routingContext,
         recentSessions,
         collapsed,
         t
      );
   }, [project, hasRoutePermission, navigate, recentSessions, collapsed, t]);

   // Determine active keys
   const selectedKeys = useMemo(() => {
      if (chatSessionId) {
         return [
            `project-${project?.projectCode}-chat-${chatSessionId}`,
            `project-${project?.projectCode}-chats`
         ];
      }

      if (currentRoute) {
         const routingContext = { project };

         // Project context-aware key resolution
         if (typeof currentRoute.key === "function") {
            const key = currentRoute.key(routingContext);
            return key ? [key] : [];
         }
         return currentRoute.key ? [currentRoute.key] : [];
      }
      return [];
   }, [chatSessionId, currentRoute, project]);

   const hasHistory = historyItems.length > 0;

   return (
      <Flex vertical style={{ height: "100%" }}>
         {/* Pinned navigation: New Chat + workspace pages */}
         <div style={{ flex: "0 0 auto" }}>
            <SideMenu
               collapsed={collapsed}
               isDarkMode={isDarkMode}
               items={topItems}
               isLoading={isProjectLoading && !project}
               selectedKeys={selectedKeys}
            />
         </div>

         {/* Scrollable chat history */}
         <div
            className="project-side-menu__chat-scroll"
            style={{
               flex: "1 1 auto",
               overflowY: "auto",
               overflowX: "hidden",
               minHeight: 0,
               borderTop: hasHistory
                  ? `1px solid ${token.colorSplit}`
                  : undefined,
               marginTop: hasHistory ? 4 : undefined
            }}
         >
            {hasHistory && (
               <SideMenu
                  collapsed={collapsed}
                  isDarkMode={isDarkMode}
                  items={historyItems}
                  isLoading={isProjectLoading && !project}
                  selectedKeys={selectedKeys}
               />
            )}
         </div>
      </Flex>
   );
};

const ProjectSideMenu = ({ collapsed, isDarkMode }: ProjectSideMenuProps) => {
   const { currentProject, isProjectLoading, projectNotFound } = useProject();

   return (
      <Flex vertical style={{ height: "100%" }}>
         {!projectNotFound && currentProject && (
            <ProjectSideMenuContent
               project={currentProject}
               collapsed={collapsed}
               isDarkMode={isDarkMode}
               isProjectLoading={isProjectLoading}
            />
         )}

         {(projectNotFound || !currentProject) && (
            <div style={{ flex: "1 1 auto" }} />
         )}
      </Flex>
   );
};

export default ProjectSideMenu;
