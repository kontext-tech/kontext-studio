// Define both route paths and menu structure in one place.
import {
   RouteNames,
   type LayoutRouteConfig,
   type RouteConfig,
   type RoutingContextInfo
} from "@/types";
import { PERMISSION_CLAIMS } from "@kontext-tech/auth";
import { translate } from "@kontext-tech/i18n";
import { getSafeIconByName } from "@kontext-tech/icons";
import { ProjectFeature, SiteFeature } from "@kontext-tech/schema";
import { withSuspense } from "@kontext-tech/ui";
import { lazy } from "react";
import { RouteRegistry } from "./RouteRegistry";

// Lazy load components using direct imports
const LoginPage = lazy(() => import("../features/auth/screens/LoginPage"));
const LocalSetupPage = lazy(
   () => import("../features/auth/screens/LocalSetupPage")
);
const FileListPage = lazy(
   () => import("../features/files/screens/FileListPage")
);
const FileDetailPage = lazy(
   () => import("../features/files/screens/FileDetailPage")
);
const NotebookDetailPage = lazy(
   () => import("../features/files/screens/NotebookDetailPage")
);
const ProjectCatalogsPage = lazy(
   () => import("../features/projects/screens/ProjectCatalogsPage")
);
const KnowledgeListPage = lazy(
   () => import("../features/knowledge/screens/KnowledgeListPage")
);
const KnowledgeDetailPage = lazy(
   () => import("../features/knowledge/screens/KnowledgeDetailPage")
);
const ProjectNewChatPage = lazy(
   () => import("../features/chat/screens/ProjectNewChatPage")
);
const ChatSessionListPage = lazy(
   () => import("../features/chat/screens/ChatSessionListPage")
);
const ChatSessionDetailPage = lazy(
   () => import("../features/chat/screens/ChatSessionDetailPage")
);
const NotFoundPage = lazy(() => import("../app/screens/NotFoundPage"));
const HomePage = lazy(() => import("../features/account/screens/HomePage"));
const SettingsPage = lazy(
   () => import("../features/account/screens/SettingsPage")
);

const AuthLayout = lazy(() => import("../layouts/AuthLayout"));
const ProjectLayout = lazy(() => import("../layouts/ProjectLayout"));
const UserLayout = lazy(() => import("../layouts/UserLayout"));

// Define the route configuration with metadata for menus, breadcrumbs and routes
export const ROUTE_CONFIG: {
   [key in RouteNames]: RouteConfig;
} = {
   [RouteNames.LOGIN]: {
      path: "/login",
      pathPattern: "/login",
      name: RouteNames.LOGIN,
      label: "routes.login",
      layout: AuthLayout,
      element: () => withSuspense(LoginPage),
      isPublic: true
   },
   [RouteNames.LOCAL_SETUP]: {
      path: "/setup",
      pathPattern: "/setup",
      name: RouteNames.LOCAL_SETUP,
      label: "routes.localSetup",
      layout: AuthLayout,
      element: () => withSuspense(LocalSetupPage),
      isPublic: true,
      visible: ({ features }) => features.includes(SiteFeature.LOCAL_MODE)
   },
   [RouteNames.HOME]: {
      path: "/",
      pathPattern: "/",
      name: RouteNames.HOME,
      key: "home",
      label: "routes.home",
      icon: "HomeOutlined",
      layout: UserLayout,
      element: () => withSuspense(HomePage),
      isPublic: false,
      fullWidth: false
   },
   [RouteNames.USER_SETTINGS]: {
      path: "/settings",
      pathPattern: "/settings",
      name: RouteNames.USER_SETTINGS,
      key: "settings",
      label: "routes.settings",
      icon: "SettingOutlined",
      parentKey: "home",
      layout: UserLayout,
      element: () => withSuspense(SettingsPage),
      isPublic: false
   },
   [RouteNames.USER_SETTINGS_APPEARANCE]: {
      path: "/settings/appearance",
      pathPattern: "/settings/appearance",
      name: RouteNames.USER_SETTINGS_APPEARANCE,
      key: "settings-appearance",
      label: "routes.appearance",
      parentKey: "settings",
      layout: UserLayout,
      element: () => withSuspense(SettingsPage),
      isPublic: false
   },
   [RouteNames.USER_MODEL_CONNECTIONS]: {
      path: "/settings/ai-models",
      pathPattern: "/settings/ai-models",
      name: RouteNames.USER_MODEL_CONNECTIONS,
      key: "settings-ai-models",
      label: "routes.aiModels",
      parentKey: "settings",
      layout: UserLayout,
      element: () => withSuspense(SettingsPage),
      isPublic: false,
      visible: ({ features }) =>
         features.includes(SiteFeature.MODEL_CONNECTIONS)
   },
   [RouteNames.USER_PYTHON_ENVIRONMENT]: {
      path: "/settings/python-environment",
      pathPattern: "/settings/python-environment",
      name: RouteNames.USER_PYTHON_ENVIRONMENT,
      key: "settings-python-environment",
      label: "routes.pythonEnvironment",
      parentKey: "settings",
      layout: UserLayout,
      element: () => withSuspense(SettingsPage),
      isPublic: false,
      visible: ({ features }) =>
         features.includes(SiteFeature.PYTHON_ENVIRONMENT)
   },
   [RouteNames.USER_SETTINGS_FILE_ACCESS]: {
      path: "/settings/file-access",
      pathPattern: "/settings/file-access",
      name: RouteNames.USER_SETTINGS_FILE_ACCESS,
      key: "settings-file-access",
      label: "routes.fileAccess",
      parentKey: "settings",
      layout: UserLayout,
      element: () => withSuspense(SettingsPage),
      isPublic: false,
      visible: ({ features }) => features.includes(SiteFeature.LOCAL_MODE)
   },
   [RouteNames.USER_SETTINGS_SAMPLE_DATA]: {
      path: "/settings/sample-data",
      pathPattern: "/settings/sample-data",
      name: RouteNames.USER_SETTINGS_SAMPLE_DATA,
      key: "settings-sample-data",
      label: "routes.sampleData",
      parentKey: "settings",
      layout: UserLayout,
      element: () => withSuspense(SettingsPage),
      isPublic: false,
      visible: ({ features }) => features.includes(SiteFeature.LOCAL_MODE)
   },
   [RouteNames.PROJECT]: {
      path: (context: RoutingContextInfo) =>
         `/project/${context.project?.projectCode}`,
      pathPattern: "/project/:projectCode",
      name: RouteNames.PROJECT,
      key: (context: RoutingContextInfo) =>
         `project-${context.project?.projectCode}-new-chat`,
      label: "routes.newChat",
      icon: "PlusOutlined",
      layout: ProjectLayout,
      element: () => withSuspense(ProjectNewChatPage),
      isPublic: false,
      allowedPermissionClaims: [PERMISSION_CLAIMS.PROJECTS_READ],
      fullWidth: true,
      fullHeight: true
   },
   [RouteNames.PROJECT_CATALOGS]: {
      path: (context: RoutingContextInfo) =>
         `/project/${context.project?.projectCode}/catalogs`,
      pathPattern: "/project/:projectCode/catalogs",
      name: RouteNames.PROJECT_CATALOGS,
      key: (context: RoutingContextInfo) =>
         `project-${context.project?.projectCode}-catalogs`,
      label: "routes.dataSources",
      icon: "DatabaseOutlined",
      layout: ProjectLayout,
      element: () => withSuspense(ProjectCatalogsPage),
      isPublic: false,
      allowedPermissionClaims: [PERMISSION_CLAIMS.PROJECTS_READ]
   },
   [RouteNames.PROJECT_CHAT_SESSIONS]: {
      path: (context: RoutingContextInfo) =>
         `/project/${context.project?.projectCode}/chats`,
      pathPattern: "/project/:projectCode/chats",
      name: RouteNames.PROJECT_CHAT_SESSIONS,
      key: (context: RoutingContextInfo) =>
         `project-${context.project?.projectCode}-chats`,
      label: "routes.chats",
      icon: "MessageOutlined",
      layout: ProjectLayout,
      element: () => withSuspense(ChatSessionListPage),
      isPublic: false,
      allowedPermissionClaims: [PERMISSION_CLAIMS.CHATSESSIONS_READ],
      requiredFeatures: [ProjectFeature.Chat]
   },
   [RouteNames.PROJECT_CHAT_SESSION_DETAIL]: {
      path: (context: RoutingContextInfo) =>
         `/project/${context.project?.projectCode}/chat/${context.additionalInfo?.sessionId}`,
      pathPattern: "/project/:projectCode/chat/:chatSessionId",
      name: RouteNames.PROJECT_CHAT_SESSION_DETAIL,
      key: (context: RoutingContextInfo) =>
         `project-${context.project?.projectCode}-chat-${context.additionalInfo?.sessionId}`,
      parentKey: (context: RoutingContextInfo) =>
         `project-${context.project?.projectCode}-chats`,
      label: (context: RoutingContextInfo) =>
         context.additionalInfo?.sessionName ||
         translate("shell", "routes.chatSession"),
      icon: "MessageOutlined",
      layout: ProjectLayout,
      element: () => withSuspense(ChatSessionDetailPage),
      isPublic: false,
      allowedPermissionClaims: [PERMISSION_CLAIMS.CHATSESSIONS_READ],
      requiredFeatures: [ProjectFeature.Chat],
      fullWidth: true,
      fullHeight: true
   },
   [RouteNames.PROJECT_FILES]: {
      path: (context: RoutingContextInfo) =>
         `/project/${context.project?.projectCode}/files`,
      pathPattern: "/project/:projectCode/files",
      name: RouteNames.PROJECT_FILES,
      key: (context: RoutingContextInfo) =>
         `project-${context.project?.projectCode}-files`,
      label: "routes.files",
      icon: "FileOutlined",
      layout: ProjectLayout,
      element: () => withSuspense(FileListPage),
      isPublic: false,
      allowedPermissionClaims: [PERMISSION_CLAIMS.RESOURCES_READ]
   },
   [RouteNames.PROJECT_KNOWLEDGE]: {
      path: (context: RoutingContextInfo) =>
         `/project/${context.project?.projectCode}/knowledge`,
      pathPattern: "/project/:projectCode/knowledge",
      name: RouteNames.PROJECT_KNOWLEDGE,
      key: (context: RoutingContextInfo) =>
         `project-${context.project?.projectCode}-knowledge`,
      label: "routes.knowledge",
      icon: "BookOutlined",
      layout: ProjectLayout,
      element: () => withSuspense(KnowledgeListPage),
      isPublic: false,
      allowedPermissionClaims: [PERMISSION_CLAIMS.PROJECTS_READ]
   },
   [RouteNames.PROJECT_KNOWLEDGE_DETAIL]: {
      path: (context: RoutingContextInfo) =>
         `/project/${context.project?.projectCode}/knowledge/${context.additionalInfo?.conceptId}`,
      pathPattern: "/project/:projectCode/knowledge/*",
      name: RouteNames.PROJECT_KNOWLEDGE_DETAIL,
      key: (context: RoutingContextInfo) =>
         `project-${context.project?.projectCode}-knowledge-${context.additionalInfo?.conceptId}`,
      parentKey: (context: RoutingContextInfo) =>
         `project-${context.project?.projectCode}-knowledge`,
      label: "routes.concept",
      icon: "BookOutlined",
      layout: ProjectLayout,
      element: () => withSuspense(KnowledgeDetailPage),
      isPublic: false,
      allowedPermissionClaims: [PERMISSION_CLAIMS.PROJECTS_READ]
   },
   [RouteNames.PROJECT_FILE_DETAIL]: {
      path: (context: RoutingContextInfo) =>
         `/project/${context.project?.projectCode}/file/${context.additionalInfo?.fileId}`,
      pathPattern: "/project/:projectCode/file/:fileId",
      name: RouteNames.PROJECT_FILE_DETAIL,
      key: (context: RoutingContextInfo) =>
         `project-${context.project?.projectCode}-file-${context.additionalInfo?.fileId}`,
      parentKey: (context: RoutingContextInfo) =>
         `project-${context.project?.projectCode}-files`,
      label: (context: RoutingContextInfo) =>
         context.additionalInfo?.fileName ||
         translate("shell", "routes.fileDetails"),
      layout: ProjectLayout,
      element: () => withSuspense(FileDetailPage),
      isPublic: false,
      allowedPermissionClaims: [PERMISSION_CLAIMS.RESOURCES_READ],
      fullWidth: true,
      fullHeight: true
   },
   [RouteNames.PROJECT_NOTEBOOK_DETAIL]: {
      path: (context: RoutingContextInfo) =>
         `/project/${context.project?.projectCode}/notebook/${context.additionalInfo?.fileId}`,
      pathPattern: "/project/:projectCode/notebook/:fileId",
      name: RouteNames.PROJECT_NOTEBOOK_DETAIL,
      key: (context: RoutingContextInfo) =>
         `project-${context.project?.projectCode}-notebook-${context.additionalInfo?.fileId}`,
      parentKey: (context: RoutingContextInfo) =>
         `project-${context.project?.projectCode}-files`,
      label: (context: RoutingContextInfo) =>
         context.additionalInfo?.fileName ||
         translate("shell", "routes.notebookDetails"),
      layout: ProjectLayout,
      element: () => withSuspense(NotebookDetailPage),
      isPublic: false,
      allowedPermissionClaims: [PERMISSION_CLAIMS.RESOURCES_READ],
      fullWidth: true,
      fullHeight: true
   },
   [RouteNames.NOT_FOUND]: {
      path: "*",
      pathPattern: "*",
      name: RouteNames.NOT_FOUND,
      label: "routes.notFound",
      layout: AuthLayout,
      element: () => withSuspense(NotFoundPage),
      isPublic: true
   }
};

/**
 * Generates a LayoutRouteConfig array from the ROUTE_CONFIG
 * This allows for dynamic routing configuration based on the current project context
 *
 * @param contextInfo Optional routing context info for dynamic routes
 * @returns LayoutRouteConfig[] ready to be used with renderRoutes
 */
export const routeRegistry = new RouteRegistry(ROUTE_CONFIG);

export const getLayoutRouteConfig = (
   contextInfo?: RoutingContextInfo
): LayoutRouteConfig[] => routeRegistry.getLayoutRouteConfig(contextInfo);

export const getRouteKey = (
   routeConfig: RouteConfig,
   context?: RoutingContextInfo
): string | undefined => routeRegistry.getRouteKey(routeConfig, context);

/**
 * Gets the parent key for a given route name with optional context information
 *
 * @param routeName The route name to get the parent key for
 * @param context Optional context information for dynamic parent keys
 * @returns The parent key for the given route or undefined if not specified
 */
export const getRouteHierarchy = (
   routeName: RouteNames,
   context?: RoutingContextInfo
): RouteConfig[] => routeRegistry.getRouteHierarchy(routeName, context);

/**
 * Gets the route configuration for a given route name with optional context information
 *
 * @param routeName The route name to get the configuration for
 * @param context Optional context information for dynamic routes
 * @returns The RouteConfig object for the given route
 */
export const getRouteConfig = (
   routeName: RouteNames,
   context?: RoutingContextInfo
): RouteConfig => {
   const routeConfig = routeRegistry.getRouteConfig(routeName, context);

   return {
      ...routeConfig,
      icon:
         typeof routeConfig.icon === "string"
            ? getSafeIconByName(routeConfig.icon)
            : routeConfig.icon
   };
};
