import type { ApiErrorResult } from "@kontext-tech/common";
import { PAGE_SIZE_OPTIONS } from "@kontext-tech/common";
import { useTranslation } from "@kontext-tech/i18n";
import { ArrowLeftRightOutlined, LoadingOutlined } from "@kontext-tech/icons";
import type { ProjectModel } from "@kontext-tech/schema";
import {
   Button,
   Col,
   Empty,
   Flex,
   Grid,
   Pagination,
   Row,
   Spin,
   Tooltip,
   Typography,
   theme
} from "antd";
import type { CSSProperties } from "react";
import { useEffect } from "react";
import ProjectFilters from "./ProjectFilters";
import { useProjectListing } from "../hooks/useProjectListing";
import ProjectListItem from "./ProjectListItem";

export interface ProjectSelectorPanelProps {
   visible?: boolean;
   currentProject?: ProjectModel | null;
   onSelectProject: (project: ProjectModel) => void;
   onOpenProject?: (project: ProjectModel) => void;
   onOpenChat?: (project: ProjectModel) => void;
   onOpenSettings?: (project: ProjectModel) => void;
   errorHandler?: (error: ApiErrorResult) => Promise<void>;
   loadingFallbackStyle?: CSSProperties;
   emptyDescription?: string;
}

const ProjectSelectorPanel: React.FC<ProjectSelectorPanelProps> = ({
   visible = true,
   currentProject,
   onSelectProject,
   onOpenProject,
   onOpenChat,
   onOpenSettings,
   errorHandler,
   loadingFallbackStyle,
   emptyDescription
}) => {
   const { useBreakpoint } = Grid;
   const screens = useBreakpoint();
   const { t } = useTranslation("projects");

   const {
      projects,
      isLoading: isProjectsLoading,
      totalCount,
      pageIndex,
      pageSize,
      searchText,
      setPageIndex,
      setPageSize,
      setSearchText,
      resetFilters,
      loadProjects
   } = useProjectListing(
      {
         initialPageSize: 10,
         lazy: true
      },
      errorHandler
   );

   useEffect(() => {
      if (!visible) {
         return;
      }

      loadProjects();
   }, [visible, loadProjects]);

   const handleSearch = (value: string) => {
      setSearchText(value);
      setPageIndex(1);
   };

   const handlePageChange = (page: number, pageSizeValue?: number) => {
      if (pageSizeValue) setPageSize(pageSizeValue);
      setPageIndex(page);
   };

   const sidebarFilters = (
      <div
         style={{
            position: screens.md ? "sticky" : "static",
            top: "20px",
            height: "fit-content"
         }}
      >
         <ProjectFilters
            searchText={searchText}
            onSearch={handleSearch}
            onResetFilters={resetFilters}
            showSearch={true}
         />
      </div>
   );

   const renderProjectList = () => {
      if (projects.length === 0) {
         return (
            <Empty description={emptyDescription ?? t("selector.noProjects")} />
         );
      }

      return (
         <Flex vertical>
            {projects.map((project) => (
               <ProjectListItem
                  key={project.id}
                  project={project}
                  isCurrentProject={
                     currentProject?.projectCode === project.projectCode
                  }
                  onSelect={onSelectProject}
                  onOpenProject={onOpenProject}
                  onOpenChat={onOpenChat}
                  onOpenSettings={onOpenSettings}
               />
            ))}
         </Flex>
      );
   };

   if (isProjectsLoading && !currentProject) {
      return (
         <Spin
            indicator={<LoadingOutlined spin />}
            style={
               loadingFallbackStyle || {
                  padding: "16px 24px"
               }
            }
         />
      );
   }

   return (
      <Row gutter={[20, 20]}>
         <Col xs={24} md={8} lg={7}>
            {sidebarFilters}
         </Col>
         <Col xs={24} md={16} lg={17}>
            <Flex vertical style={{ width: "100%" }}>
               {renderProjectList()}
               {totalCount > 0 && (
                  <Flex justify="end" style={{ marginTop: "12px" }}>
                     <Pagination
                        current={pageIndex}
                        pageSize={pageSize}
                        total={totalCount}
                        onChange={handlePageChange}
                        showSizeChanger={false}
                        pageSizeOptions={PAGE_SIZE_OPTIONS}
                     />
                  </Flex>
               )}
            </Flex>
         </Col>
      </Row>
   );
};

export interface ProjectSelectorTriggerProps {
   currentProject?: ProjectModel | null;
   onClick: () => void;
   inSidebar?: boolean;
   collapsed?: boolean;
}

export const ProjectSelectorTrigger: React.FC<ProjectSelectorTriggerProps> = ({
   currentProject,
   onClick,
   inSidebar = false,
   collapsed = false
}) => {
   const { token } = theme.useToken();
   const { t } = useTranslation("projects");

   if (inSidebar && collapsed) {
      return (
         <Tooltip placement="right" title={t("selector.switchProject")}>
            <Button
               type="text"
               icon={<ArrowLeftRightOutlined />}
               onClick={onClick}
               aria-label={t("selector.switchProject")}
               style={{
                  width: "100%",
                  height: "56px",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  borderRadius: 0,
                  borderBottom: `1px solid ${token.colorBorderSecondary}`,
                  fontSize: "16px"
               }}
            />
         </Tooltip>
      );
   }

   if (inSidebar) {
      return (
         <Button
            type="text"
            onClick={onClick}
            aria-label={
               currentProject
                  ? t("selector.switchProjectFrom", {
                       name: currentProject.projectName
                    })
                  : t("selector.selectProjectAction")
            }
            style={{
               width: "100%",
               height: "56px",
               padding: "10px 14px",
               display: "block",
               textAlign: "left",
               borderRadius: 0,
               borderBottom: `1px solid ${token.colorBorderSecondary}`,
               position: "relative"
            }}
         >
            <Flex
               align="center"
               justify="space-between"
               style={{ marginTop: "4px" }}
            >
               <Flex
                  align="center"
                  gap="small"
                  style={{ maxWidth: "calc(100% - 24px)" }}
               >
                  <Typography.Text
                     ellipsis={{ tooltip: currentProject?.projectName }}
                     strong
                  >
                     {currentProject
                        ? currentProject.projectName
                        : t("selector.selectProject")}
                  </Typography.Text>
               </Flex>
               <ArrowLeftRightOutlined
                  style={{
                     fontSize: "16px",
                     fontWeight: 500,
                     color: token.colorPrimary
                  }}
                  title={t("selector.switchProject")}
               />
            </Flex>
         </Button>
      );
   }

   return (
      <Button
         onClick={onClick}
         style={{
            maxWidth: "280px",
            display: "flex",
            alignItems: "center",
            padding: "6px 10px"
         }}
      >
         <Flex align="center" gap="small" style={{ width: "100%" }}>
            <Typography.Text
               ellipsis={{ tooltip: currentProject?.projectName }}
               style={{
                  maxWidth: "160px",
                  fontWeight: 500,
                  display: "block"
               }}
            >
               {currentProject
                  ? currentProject.projectName
                  : t("selector.selectProject")}
            </Typography.Text>
         </Flex>
      </Button>
   );
};

export default ProjectSelectorPanel;
