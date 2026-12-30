import PageContainer from "@/components/layout/PageContainer";
import { useApiErrorHandler } from "@/hooks/useApiErrorHandler";
import { useRoute } from "@/hooks/useRoute";
import { useSampleData } from "@/hooks/useSampleData";
import { RouteNames } from "@/types";
import { PAGE_SIZE_OPTIONS, formatTimeAgo } from "@kontext-tech/common";
import {
   ArrowRightOutlined,
   CheckCircleOutlined,
   DatabaseOutlined,
   ExclamationCircleOutlined,
   MessageOutlined,
   PlusOutlined,
   SparklesOutlined
} from "@kontext-tech/icons";
import { useUser } from "@kontext-tech/identity";
import { useTranslation } from "@kontext-tech/i18n";
import {
   ProjectCreateModal,
   useProject,
   useProjectListing
} from "@kontext-tech/project";
import { SiteFeature, type ProjectModel } from "@kontext-tech/schema";
import { useSiteConfigStore } from "@kontext-tech/common";
import { useTheme } from "@kontext-tech/theme";
import { DebouncedSearch, useUiApp } from "@kontext-tech/ui";
import {
   Alert,
   Button,
   Flex,
   Pagination,
   Skeleton,
   Space,
   Typography,
   theme
} from "antd";
import { useMemo, useState, type CSSProperties } from "react";
import { useNavigate } from "react-router-dom";
import ProjectSettingsModal from "@/features/projects/components/ProjectSettingsModal";
import HomeProjectCard from "../components/HomeProjectCard";
import {
   useRecentChats,
   useWorkspaceReadiness,
   type ReadinessItem
} from "../hooks/useHomeData";

const { Text } = Typography;

const HomePage = () => {
   const { t } = useTranslation("home");
   const navigate = useNavigate();
   const { user } = useUser();
   const apiErrorHandler = useApiErrorHandler();
   const { message } = useUiApp();
   const {
      getGeneralRoutePath,
      getProjectCatalogsPath,
      getProjectChatPath,
      getProjectChatSessionDetailPath
   } = useRoute();
   const { token } = theme.useToken();
   const { isDarkMode } = useTheme();
   const { setCurrentProject } = useProject();
   const siteConfig = useSiteConfigStore((state) => state.siteConfig);
   const isLocalMode =
      siteConfig?.features?.includes(SiteFeature.LOCAL_MODE) ?? false;
   const [showCreateModal, setShowCreateModal] = useState(false);
   const [settingsProject, setSettingsProject] = useState<ProjectModel | null>(
      null
   );

   const {
      projects,
      isLoading,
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
         initialPageSize: 9
      },
      apiErrorHandler
   );
   const {
      settings: sampleDataSettings,
      restoreSampleProject,
      isRestoring: isRestoringSampleProject
   } = useSampleData({ enabled: isLocalMode });
   const smokeProfile = sampleDataSettings?.profiles.find(
      (profile) => profile.profile === "smoke"
   );
   const canRestoreSampleProject = Boolean(
      isLocalMode &&
      sampleDataSettings &&
      !sampleDataSettings.sampleProjectExists &&
      smokeProfile?.bundled
   );

   const { recentChats } = useRecentChats(projects);
   const {
      items: readinessItems,
      latestProject,
      needsSetup,
      modelLabel,
      dataLabel
   } = useWorkspaceReadiness();

   // Optional tooling stays visible while the checklist is open, but comes
   // last and does not keep the panel open on its own.
   const visibleReadinessItems = useMemo(() => {
      const ordered = [...readinessItems].sort(
         (a, b) => Number(Boolean(a.optional)) - Number(Boolean(b.optional))
      );
      return ordered.filter((item) => !item.optional || item.state !== "ready");
   }, [readinessItems]);

   const homeStyle = useMemo(
      () =>
         ({
            "--home-surface": token.colorBgContainer,
            "--home-border": token.colorBorderSecondary,
            "--home-accent": token.colorPrimary,
            "--home-accent-soft": token.colorPrimaryBg,
            "--home-accent-border": token.colorPrimaryBorder,
            "--home-fill-soft": token.colorFillQuaternary,
            "--home-text": token.colorText,
            "--home-muted": token.colorTextSecondary,
            "--home-muted-soft": token.colorTextTertiary,
            "--home-shadow": isDarkMode
               ? "0 10px 30px rgba(0, 0, 0, 0.45)"
               : "0 10px 30px rgba(15, 23, 42, 0.10)"
         }) as CSSProperties,
      [token, isDarkMode]
   );

   const gradientStyle = {
      ["--gradient-start"]: token.colorPrimary,
      ["--gradient-end"]: token.colorInfo
   } as CSSProperties;

   const handleSearch = (value: string) => {
      setSearchText(value);
      setPageIndex(1);
   };

   const handlePageChange = (page: number, pageSizeValue?: number) => {
      if (pageSizeValue) setPageSize(pageSizeValue);
      setPageIndex(page);
   };

   const openProject = (project: ProjectModel) => {
      setCurrentProject(project);
      navigate(getProjectChatPath(project));
   };

   const openProjectSettings = (project: ProjectModel) => {
      setSettingsProject(project);
   };

   const openChatSession = (
      sessionId: string,
      sessionName: string,
      project: ProjectModel
   ) => {
      setCurrentProject(project);
      navigate(
         getProjectChatSessionDetailPath(project, sessionId, sessionName)
      );
   };

   const handleProjectCreated = (project?: ProjectModel) => {
      setShowCreateModal(false);
      if (project) {
         setCurrentProject(project);
         navigate(getProjectChatPath(project));
      }
   };

   const handleRestoreSampleProject = async () => {
      try {
         await restoreSampleProject();
         await loadProjects();
         message.success(t("sampleData.restored"));
      } catch (error) {
         message.error(
            error instanceof Error
               ? error.message
               : t("sampleData.restoreFailed")
         );
      }
   };

   const firstName = user?.firstName?.trim();
   const hasPersonalName =
      Boolean(firstName) && firstName?.toLowerCase() !== "local";
   const displayName = hasPersonalName ? firstName : undefined;
   const hasActiveFilters = searchText.length > 0;
   const projectCountLabel = t("projects.count", { count: totalCount });

   const readinessActions: Record<
      ReadinessItem["key"],
      { label: string; run: () => void }
   > = {
      model: {
         label: t("actions.connect"),
         run: () =>
            navigate(getGeneralRoutePath(RouteNames.USER_MODEL_CONNECTIONS))
      },
      data: latestProject
         ? {
              label: t("actions.addData"),
              run: () => navigate(getProjectCatalogsPath(latestProject))
           }
         : {
              label: t("actions.createProject"),
              run: () => setShowCreateModal(true)
           },
      artifact: latestProject
         ? {
              label: t("actions.askQuestion"),
              run: () => navigate(getProjectChatPath(latestProject))
           }
         : {
              label: t("actions.createProject"),
              run: () => setShowCreateModal(true)
           },
      python: {
         label: t("actions.prepare"),
         run: () =>
            navigate(getGeneralRoutePath(RouteNames.USER_PYTHON_ENVIRONMENT))
      }
   };

   const modelNeedsSetup =
      readinessItems.find((item) => item.key === "model")?.state === "missing";

   const renderReadinessItem = (item: ReadinessItem) => {
      const action = readinessActions[item.key];
      const isReady = item.state === "ready";

      return (
         <div className="home-setup__item" key={item.key}>
            <span className="home-setup__icon">
               {isReady ? (
                  <CheckCircleOutlined style={{ color: token.colorSuccess }} />
               ) : (
                  <ExclamationCircleOutlined
                     style={{ color: token.colorWarning }}
                  />
               )}
            </span>
            <div className="home-setup__copy">
               <Text strong>
                  {item.title}
                  {item.optional ? t("readiness.optionalSuffix") : ""}
               </Text>
               <Text type="secondary">{item.detail}</Text>
            </div>
            {!isReady && item.state === "missing" && (
               <Button size="small" type="link" onClick={action.run}>
                  {action.label}
               </Button>
            )}
         </div>
      );
   };

   const renderHero = () => (
      <section className="home-hero">
         <div className="home-hero__copy">
            <span className="home-eyebrow">
               {isLocalMode
                  ? t("hero.eyebrowLocal")
                  : t("hero.eyebrowWorkspace")}
            </span>
            <h1 className="home-title">
               {displayName ? (
                  <>
                     {t("hero.greetingPrefix")}
                     <span className="gradient-text" style={gradientStyle}>
                        {displayName}
                     </span>
                  </>
               ) : (
                  t("hero.welcomeBack")
               )}
            </h1>
            <p className="home-subtitle">{t("hero.subtitle")}</p>
            <div className="home-hero__status">
               {!hasActiveFilters && (
                  <span className="home-status-chip">{projectCountLabel}</span>
               )}
               {modelLabel && (
                  <span className="home-status-chip">
                     <SparklesOutlined />
                     {modelLabel}
                  </span>
               )}
               {dataLabel && (
                  <span className="home-status-chip">
                     <DatabaseOutlined />
                     {dataLabel}
                  </span>
               )}
            </div>
         </div>
         <Flex className="home-hero__actions" gap="small" wrap align="center">
            <Button
               type="primary"
               icon={<PlusOutlined />}
               disabled={!isLocalMode}
               onClick={() => setShowCreateModal(true)}
            >
               {t("hero.createProject")}
            </Button>
         </Flex>
      </section>
   );

   const renderSetup = () =>
      needsSetup && visibleReadinessItems.length > 0 ? (
         <section className="home-setup" aria-label={t("setup.aria")}>
            <div className="home-setup__intro">
               <span className="home-setup__badge">{t("setup.badge")}</span>
               <Text strong>{t("setup.title")}</Text>
               <Text type="secondary">{t("setup.description")}</Text>
            </div>
            <div className="home-setup__items">
               {visibleReadinessItems.map(renderReadinessItem)}
            </div>
         </section>
      ) : null;

   const renderRecentChats = () =>
      recentChats.length > 0 ? (
         <section className="home-section">
            <div className="home-section__head">
               <div>
                  <h2 className="home-section__title">{t("recent.title")}</h2>
                  <span className="home-section__sub">
                     {t("recent.subtitle")}
                  </span>
               </div>
            </div>
            <div className="home-recent-grid">
               {recentChats.map(({ session, project }) => (
                  <a
                     key={session.id}
                     className="home-recent-card"
                     href={getProjectChatSessionDetailPath(
                        project,
                        session.id,
                        session.sessionName
                     )}
                     onClick={(event) => {
                        event.preventDefault();
                        openChatSession(
                           session.id,
                           session.sessionName,
                           project
                        );
                     }}
                  >
                     <span className="home-recent-card__icon">
                        <MessageOutlined />
                     </span>
                     <span className="home-recent-card__body">
                        <span className="home-recent-card__title">
                           {session.sessionName || t("recent.untitled")}
                        </span>
                        <span className="home-recent-card__meta">
                           {project.projectName} ·{" "}
                           {formatTimeAgo(
                              session.dateModified ?? session.dateCreated
                           )}
                        </span>
                     </span>
                     <ArrowRightOutlined className="home-recent-card__arrow" />
                  </a>
               ))}
            </div>
         </section>
      ) : null;

   const renderProjects = () => (
      <section className="home-section">
         <div className="home-section__head">
            <div>
               <h2 className="home-section__title">{t("projects.title")}</h2>
               <span className="home-section__sub">
                  {hasActiveFilters
                     ? t("projects.matching", { count: totalCount })
                     : t("projects.inWorkspace", { count: totalCount })}
               </span>
            </div>
            <div className="home-toolbar">
               <DebouncedSearch
                  key={searchText}
                  placeholder={t("projects.searchPlaceholder")}
                  allowClear
                  defaultValue={searchText}
                  onSearch={handleSearch}
                  style={{ width: 240 }}
               />
               {hasActiveFilters && (
                  <Button type="link" size="small" onClick={resetFilters}>
                     {t("projects.clear")}
                  </Button>
               )}
            </div>
         </div>

         {canRestoreSampleProject && (
            <Alert
               type="info"
               showIcon
               style={{ marginBottom: 16 }}
               message={t("sampleData.missingTitle")}
               description={t("sampleData.missingDescription")}
               action={
                  <Button
                     size="small"
                     loading={isRestoringSampleProject}
                     onClick={() => void handleRestoreSampleProject()}
                  >
                     {t("sampleData.restore")}
                  </Button>
               }
            />
         )}

         {isLoading ? (
            <div className="home-project-grid">
               {[0, 1, 2].map((index) => (
                  <div className="home-project-card" key={index}>
                     <Skeleton active paragraph={{ rows: 3 }} />
                  </div>
               ))}
            </div>
         ) : projects.length === 0 ? (
            <div className="home-empty">
               <span className="home-empty__icon">
                  <SparklesOutlined />
               </span>
               <h3 className="home-empty__title">
                  {hasActiveFilters
                     ? t("projects.emptyFilteredTitle")
                     : t("projects.emptyTitle")}
               </h3>
               <p className="home-empty__copy">
                  {hasActiveFilters
                     ? t("projects.emptyFilteredCopy")
                     : t("projects.emptyCopy")}
               </p>
               <Space wrap>
                  {hasActiveFilters ? (
                     <Button onClick={resetFilters}>
                        {t("projects.clearFilters")}
                     </Button>
                  ) : (
                     <Button
                        type="primary"
                        icon={<PlusOutlined />}
                        disabled={!isLocalMode}
                        onClick={() => setShowCreateModal(true)}
                     >
                        {t("hero.createProject")}
                     </Button>
                  )}
                  {modelNeedsSetup && (
                     <Button
                        onClick={() =>
                           navigate(
                              getGeneralRoutePath(
                                 RouteNames.USER_MODEL_CONNECTIONS
                              )
                           )
                        }
                     >
                        {t("projects.connectModel")}
                     </Button>
                  )}
               </Space>
               {!hasActiveFilters && (
                  <p className="home-empty__copy">
                     {t("projects.emptyFooter")}
                  </p>
               )}
            </div>
         ) : (
            <div className="home-project-grid">
               {projects.map((project) => (
                  <HomeProjectCard
                     key={project.id}
                     project={project}
                     onOpenProject={openProject}
                     onOpenChat={openProject}
                     onOpenSettings={openProjectSettings}
                  />
               ))}
               {isLocalMode && (
                  <button
                     type="button"
                     className="home-project-card home-project-card--new"
                     onClick={() => setShowCreateModal(true)}
                  >
                     <span className="home-project-card__new-icon">
                        <PlusOutlined />
                     </span>
                     <span className="home-project-card__new-title">
                        {t("hero.createProject")}
                     </span>
                     <span className="home-project-card__new-copy">
                        {t("projects.newCardCopy")}
                     </span>
                  </button>
               )}
            </div>
         )}

         {totalCount > pageSize && (
            <Flex justify="flex-end" className="home-pagination">
               <Pagination
                  current={pageIndex}
                  pageSize={pageSize}
                  total={totalCount}
                  showSizeChanger
                  pageSizeOptions={PAGE_SIZE_OPTIONS}
                  onChange={handlePageChange}
                  onShowSizeChange={(current, size) =>
                     handlePageChange(current, size)
                  }
               />
            </Flex>
         )}
      </section>
   );

   return (
      <>
         <PageContainer
            key={`home-${user?.id || "guest"}`}
            title={t("page.title")}
            description={t("page.description")}
            routeName={RouteNames.HOME}
            showBreadcrumb={false}
            showPageTitle={false}
            contentMaxWidth={1240}
         >
            <div className="home-page" style={homeStyle}>
               {renderHero()}
               {renderSetup()}
               {renderRecentChats()}
               {renderProjects()}
            </div>
         </PageContainer>

         <ProjectCreateModal
            open={showCreateModal}
            onCancel={() => setShowCreateModal(false)}
            onSuccess={handleProjectCreated}
            errorHandler={apiErrorHandler}
            notifySuccess={(content) => message.success(content)}
            notifyError={(content) => message.error(content)}
         />

         <ProjectSettingsModal
            open={Boolean(settingsProject)}
            project={settingsProject}
            onClose={() => setSettingsProject(null)}
            onProjectUpdated={() => loadProjects()}
         />
      </>
   );
};

export default HomePage;
