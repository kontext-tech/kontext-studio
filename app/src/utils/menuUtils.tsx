import { getRouteConfig, routeRegistry } from "@/routing";
import { RouteNames, type RoutingContextInfo } from "@/types";
import type { RouteVisibilityContext } from "@/types/routeTypes";
import { translate } from "@kontext-tech/i18n";
import { createIconFromName } from "@kontext-tech/icons";
import {
   type ChatSessionModel,
   type ProjectModel,
   type SiteConfigResponse
} from "@kontext-tech/schema";
import { Button, Flex } from "antd";
import type { MenuProps } from "antd/es/menu";

// Ant Design Menu types are highly recursive. To avoid "is excessively deep and possibly infinite"
// errors or union narrowing issues during build, we use specific type guards where needed
// or cast to any for event handlers on complex generated items.
export type MenuItem = Required<MenuProps>["items"][number];

/** Translator scoped to the shell namespace (pass `t` from `useTranslation`). */
export type MenuTranslator = (key: string) => string;

const defaultMenuTranslator: MenuTranslator = (key) => translate("shell", key);

/** Number of recent chats shown in the sidebar before linking to the full list. */
export const RECENT_CHAT_LIMIT = 8;

/**
 * Result structure for project menu items
 */
export interface ProjectMenuResult {
   /** Pinned actions and pages (New Chat, workspace surfaces). */
   topItems: MenuItem[];
   /** Scrollable chat history with a link to the full chats page. */
   historyItems: MenuItem[];
}

const getMenuItem = (
   routeName: RouteNames,
   context: RoutingContextInfo,
   navigate: (path: string) => void,
   t: MenuTranslator,
   visibilityCtx?: RouteVisibilityContext
): MenuItem => {
   const routeConfig = getRouteConfig(routeName, context);
   const navigationMetadata = routeRegistry.getNavigationMetadata(
      routeName,
      context
   );
   if (!routeConfig) {
      return null;
   }

   // Evaluate visibility predicate if present
   if (navigationMetadata.visible) {
      const ctx: RouteVisibilityContext = visibilityCtx ?? {
         features: []
      };
      if (!navigationMetadata.visible(ctx)) return null;
   }

   const icon =
      typeof navigationMetadata.icon === "string"
         ? createIconFromName(navigationMetadata.icon)
         : navigationMetadata.icon;

   return {
      key: navigationMetadata.key as string,
      label: t(navigationMetadata.label as string),
      icon,
      onClick: () => navigate(routeConfig.path as string)
   };
};

/**
 * Generates menu items for the project sidebar.
 *
 * Stable navigation stays pinned at the top so a long chat history can never
 * push it off-screen:
 *  - Top (pinned): New Chat, divider, then pages (Files, Data Sources, Knowledge)
 *    at the same level
 *  - History (scrollable): capped recent chats with a "See all" link to the
 *    chats page
 *
 * @param project project data
 * @param navigate Navigation function
 * @param hasRoutePermission Function to check if user has permission for a route
 * @param context Full routing context for robust permission checking
 * @param recentChatSessions Recent chat sessions
 * @param collapsed Whether the sidebar is collapsed
 * @returns Pinned top items and scrollable history items
 */
export const getProjectMenuItems = (
   project: ProjectModel | null,
   navigate: (path: string) => void,
   hasRoutePermission: (
      routeName: RouteNames,
      context?: RoutingContextInfo
   ) => boolean,
   context?: RoutingContextInfo,
   recentChatSessions: ChatSessionModel[] = [],
   collapsed: boolean = false,
   t: MenuTranslator = defaultMenuTranslator
): ProjectMenuResult => {
   if (!project) {
      return { topItems: [], historyItems: [] };
   }

   // Create routing context for the project, merging with provided context
   const routingContext: RoutingContextInfo = {
      project: project,
      ...context
   };

   const topItems: MenuItem[] = [];
   const historyItems: MenuItem[] = [];

   const projectCode = project.projectCode;

   // 1. New Chat (pinned top action)
   if (hasRoutePermission(RouteNames.PROJECT, routingContext)) {
      const newChat = getMenuItem(
         RouteNames.PROJECT,
         routingContext,
         navigate,
         t
      );
      if (newChat) {
         topItems.push(newChat);
      }
   }

   // 2. Workspace pages (pinned), flat at the same level as New Chat.
   const workspaceRoutes = [
      RouteNames.PROJECT_FILES,
      RouteNames.PROJECT_CATALOGS,
      RouteNames.PROJECT_KNOWLEDGE
   ];
   const workspaceItems = workspaceRoutes
      .filter((routeName) => hasRoutePermission(routeName, routingContext))
      .map((routeName) => getMenuItem(routeName, routingContext, navigate, t))
      .filter((item): item is MenuItem => Boolean(item));

   if (workspaceItems.length > 0) {
      if (topItems.length > 0) {
         topItems.push({
            type: "divider",
            key: `project-${projectCode}-nav-divider`
         } as MenuItem);
      }
      topItems.push(...workspaceItems);
   }

   // 3. Chat history (scrollable). Cap the list; "See all" opens the chats
   // page for full history and search.
   if (
      hasRoutePermission(RouteNames.PROJECT_CHAT_SESSIONS, routingContext) &&
      !collapsed
   ) {
      const recentChatItems: MenuItem[] = recentChatSessions
         .slice(0, RECENT_CHAT_LIMIT)
         .map(
            (session) =>
               ({
                  key: `project-${projectCode}-chat-${session.id}`,
                  label:
                     session.sessionName ||
                     translate("shell", "menu.untitledChat"),
                  onClick: () => {
                     const detailContext: RoutingContextInfo = {
                        ...routingContext,
                        additionalInfo: {
                           sessionId: session.id,
                           sessionName: session.sessionName
                        }
                     };
                     const detailRoute = getRouteConfig(
                        RouteNames.PROJECT_CHAT_SESSION_DETAIL,
                        detailContext
                     );
                     if (detailRoute) {
                        navigate(detailRoute.path as string);
                     }
                  }
               }) as MenuItem
         );

      if (recentChatItems.length > 0) {
         historyItems.push({
            type: "group",
            key: `project-${projectCode}-chat-history`,
            label: (
               <Flex align="center" justify="space-between" gap={8}>
                  <span>{t("menu.chats")}</span>
                  <Button
                     type="link"
                     size="small"
                     onClick={(event) => {
                        event.stopPropagation();
                        const chatSessionsRoute = getRouteConfig(
                           RouteNames.PROJECT_CHAT_SESSIONS,
                           routingContext
                        );
                        if (chatSessionsRoute) {
                           navigate(chatSessionsRoute.path as string);
                        }
                     }}
                     style={{ padding: 0, height: "auto", fontSize: 12 }}
                  >
                     {t("menu.seeAllChats")}
                  </Button>
               </Flex>
            ),
            children: recentChatItems
         } as MenuItem);
      }
   }

   return { topItems, historyItems };
};

/**
 * Generates menu items for the user navigation
 *
 * @param navigate Navigation function
 * @param siteConfig Site configuration from the server (determines feature visibility)
 * @returns Array of menu items
 */
export const getUserMenuItems = (
   navigate: (path: string) => void,
   siteConfig?: SiteConfigResponse | null,
   t: MenuTranslator = defaultMenuTranslator
): MenuItem[] => {
   // Build visibility context from server-advertised features.
   const visibilityCtx: RouteVisibilityContext = {
      features: siteConfig?.features ?? []
   };

   // Build each section independently then join with dividers, so that
   // feature-gated items hidden on this environment don't leave behind
   // orphaned dividers.

   const workspaceItems: MenuItem[] = [];
   const homeMenuItem = getMenuItem(
      RouteNames.HOME,
      {},
      navigate,
      t,
      visibilityCtx
   );
   if (homeMenuItem) workspaceItems.push(homeMenuItem);

   const settingsItems: MenuItem[] = [];
   const settingsMenuItem = getMenuItem(
      RouteNames.USER_SETTINGS,
      {},
      navigate,
      t,
      visibilityCtx
   );
   if (settingsMenuItem) settingsItems.push(settingsMenuItem);

   // Join non-empty sections with dividers (no leading/trailing dividers)
   const sections = [workspaceItems, settingsItems].filter(
      (section) => section.length > 0
   );
   return sections.reduce<MenuItem[]>((acc, section, idx) => {
      if (idx > 0) acc.push({ type: "divider" } as MenuItem);
      return acc.concat(section);
   }, []);
};
