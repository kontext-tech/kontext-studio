import { useWorkspaceDataSummary } from "@/features/projects/hooks/useProjectDataSummary";
import { useApiErrorHandler } from "@/hooks/useApiErrorHandler";
import { homeQueryKeys } from "./queryKeys";
import { usePythonEnvironment } from "@/hooks/usePythonEnvironment";
import { useDataService, useService } from "@kontext-tech/app-runtime/hooks";
import { ModelProviderService } from "@kontext-tech/account";
import { ChatService } from "@kontext-tech/chat";
import { FileService, useFileService } from "@kontext-tech/file";
import { ProjectService } from "@kontext-tech/project";
import {
   SiteFeature,
   type ChatSessionModel,
   type FileFormatType,
   type ModelConnection,
   type ProjectModel
} from "@kontext-tech/schema";
import { useSiteConfigStore } from "@kontext-tech/common";
import { translate, useTranslation } from "@kontext-tech/i18n";
import { useQueries, useQuery } from "@tanstack/react-query";
import { useMemo } from "react";

type ReadinessState = "loading" | "ready" | "missing" | "unknown";

interface RecentChat {
   session: ChatSessionModel;
   project: ProjectModel;
}

export interface ReadinessItem {
   key: "model" | "data" | "artifact" | "python";
   state: ReadinessState;
   title: string;
   detail: string;
   optional?: boolean;
}

const ARTIFACT_FILE_TYPES: FileFormatType[] = [
   "Chart",
   "DataTable",
   "Notebook"
];

const PROJECTS_PAGE_SIZE = 100;

async function fetchAllProjects(
   projectService: ProjectService
): Promise<ProjectModel[]> {
   const firstPage = await projectService.getFilteredProjects(
      undefined,
      1,
      PROJECTS_PAGE_SIZE
   );
   if (!firstPage.succeed || !firstPage.data) {
      throw new Error(
         firstPage.error?.title || translate("home", "errors.loadProjects")
      );
   }

   const projects = [...firstPage.data.items];
   const totalPages = firstPage.data.totalPages ?? 1;
   for (let pageIndex = 2; pageIndex <= totalPages; pageIndex += 1) {
      const page = await projectService.getFilteredProjects(
         undefined,
         pageIndex,
         PROJECTS_PAGE_SIZE
      );
      if (!page.succeed || !page.data) {
         throw new Error(
            page.error?.title || translate("home", "errors.loadProjects")
         );
      }
      projects.push(...page.data.items);
   }

   return projects;
}

const artifactsQueryOptions = (
   fileService: FileService,
   projectId: string
) => ({
   queryKey: homeQueryKeys.readiness.artifacts(projectId),
   staleTime: 30_000,
   queryFn: async () => {
      const response = await fileService.getPaginatedFiles(
         projectId,
         1,
         1,
         undefined,
         ARTIFACT_FILE_TYPES
      );
      if (!response.succeed || !response.data) {
         throw new Error(translate("home", "errors.loadProjectOutputs"));
      }
      return response.data.totalCount;
   }
});

const sessionTimestamp = (session: ChatSessionModel) =>
   new Date(session.dateModified ?? session.dateCreated).getTime();

const projectTimestamp = (project: ProjectModel) =>
   new Date(project.dateModified ?? project.dateCreated ?? 0).getTime();

/**
 * Recent chats across the user's most recently touched projects. The API is
 * project-scoped, so this fans out over the top projects and keeps the newest
 * sessions; a failing project is skipped rather than failing the whole block.
 */
export function useRecentChats(projects: ProjectModel[], limit = 4) {
   const apiErrorHandler = useApiErrorHandler();
   const chatService = useDataService(ChatService, apiErrorHandler);

   const recentProjects = useMemo(
      () =>
         [...projects]
            .sort((a, b) => projectTimestamp(b) - projectTimestamp(a))
            .slice(0, 2),
      [projects]
   );

   const projectKey = recentProjects.map((project) => project.id).join("|");

   const query = useQuery<RecentChat[]>({
      queryKey: homeQueryKeys.recentChats(projectKey),
      enabled: recentProjects.length > 0,
      staleTime: 60_000,
      queryFn: async () => {
         const results = await Promise.all(
            recentProjects.map(async (project) => {
               const response = await chatService.getFilteredChatSessions(
                  project.id,
                  undefined,
                  1,
                  3,
                  true
               );

               if (!response.succeed || !response.data) {
                  return [];
               }

               return response.data.items.map((session) => ({
                  session,
                  project
               }));
            })
         );

         return results
            .flat()
            .sort(
               (a, b) =>
                  sessionTimestamp(b.session) - sessionTimestamp(a.session)
            )
            .slice(0, limit);
      }
   });

   return {
      recentChats: query.data ?? [],
      isLoading: query.isLoading
   };
}

/**
 * Setup state for the local workspace. Only checks the pieces the running
 * profile exposes; anything unavailable in this deployment is omitted.
 *
 * Data and first-output checks cover every project, so an empty project does
 * not make a workspace with existing data look incomplete.
 */
export function useWorkspaceReadiness() {
   const { t } = useTranslation("home");
   const apiErrorHandler = useApiErrorHandler();
   const siteConfig = useSiteConfigStore((state) => state.siteConfig);
   const features = siteConfig?.features ?? [];

   const hasModelConnections = features.includes(SiteFeature.MODEL_CONNECTIONS);
   const hasPythonEnvironment = features.includes(
      SiteFeature.PYTHON_ENVIRONMENT
   );

   const modelProviderService = useService(
      ModelProviderService,
      apiErrorHandler
   );
   const projectService = useService(ProjectService, apiErrorHandler);
   const fileService = useFileService(apiErrorHandler);

   const projectsQuery = useQuery<ProjectModel[]>({
      queryKey: homeQueryKeys.readiness.projects,
      staleTime: 30_000,
      queryFn: () => fetchAllProjects(projectService)
   });
   const allProjects = useMemo(
      () => projectsQuery.data ?? [],
      [projectsQuery.data]
   );
   const latestProject = useMemo(
      () =>
         [...allProjects].sort(
            (a, b) => projectTimestamp(b) - projectTimestamp(a)
         )[0],
      [allProjects]
   );
   const projectIds = useMemo(
      () =>
         allProjects
            .map((project) => project.id)
            .filter((id): id is string => Boolean(id)),
      [allProjects]
   );
   const workspaceData = useWorkspaceDataSummary(allProjects);

   const modelsQuery = useQuery<ModelConnection[]>({
      queryKey: homeQueryKeys.modelConnections,
      enabled: hasModelConnections,
      staleTime: 30_000,
      queryFn: async () => {
         const response = await modelProviderService.getModelProviders();
         if (!response.succeed || !response.data) {
            throw new Error(translate("home", "errors.loadModelProviders"));
         }
         return response.data;
      }
   });

   const artifactQueries = useQueries({
      queries: projectIds.map((projectId) =>
         artifactsQueryOptions(fileService, projectId)
      )
   });

   const python = usePythonEnvironment({ enabled: hasPythonEnvironment });

   const model: ReadinessItem | null = hasModelConnections
      ? (() => {
           if (modelsQuery.isLoading) {
              return {
                 key: "model",
                 state: "loading",
                 title: t("readiness.model.title"),
                 detail: t("readiness.model.checking")
              };
           }

           if (modelsQuery.isError) {
              return {
                 key: "model",
                 state: "unknown",
                 title: t("readiness.model.title"),
                 detail: t("readiness.model.unavailable")
              };
           }

           const enabled = (modelsQuery.data ?? []).filter(
              (connection) =>
                 connection.enabled !== false &&
                 connection.validationState === "valid"
           );
           const preferred =
              enabled.find((connection) => connection.isDefault) ?? enabled[0];

           return {
              key: "model",
              state: preferred ? "ready" : "missing",
              title: t("readiness.model.title"),
              detail: preferred
                 ? preferred.displayName
                 : t("readiness.model.connect")
           };
        })()
      : null;

   const dataItem: ReadinessItem = (() => {
      if (projectsQuery.isLoading) {
         return {
            key: "data",
            state: "loading",
            title: t("readiness.data.title"),
            detail: t("readiness.data.checking")
         };
      }

      if (projectsQuery.isError) {
         return {
            key: "data",
            state: "unknown",
            title: t("readiness.data.title"),
            detail: t("readiness.data.unavailable")
         };
      }

      if (allProjects.length === 0) {
         return {
            key: "data",
            state: "missing",
            title: t("readiness.data.title"),
            detail: t("readiness.data.createProject")
         };
      }

      if (workspaceData.isLoading) {
         return {
            key: "data",
            state: "loading",
            title: t("readiness.data.title"),
            detail: t("readiness.data.checking")
         };
      }

      if (workspaceData.fileCount > 0) {
         return {
            key: "data",
            state: "ready",
            title: t("readiness.data.title"),
            detail: t("readiness.data.files", {
               count: workspaceData.fileCount
            })
         };
      }

      if (workspaceData.externalSourceCount > 0) {
         return {
            key: "data",
            state: "ready",
            title: t("readiness.data.title"),
            detail: t("readiness.data.sources", {
               count: workspaceData.externalSourceCount
            })
         };
      }

      if (workspaceData.isError) {
         return {
            key: "data",
            state: "unknown",
            title: t("readiness.data.title"),
            detail: t("readiness.data.unavailable")
         };
      }

      return {
         key: "data",
         state: "missing",
         title: t("readiness.data.title"),
         detail: t("readiness.data.addData")
      };
   })();

   const artifactItem: ReadinessItem | null = (() => {
      if (projectsQuery.isLoading) {
         return {
            key: "artifact",
            state: "loading",
            title: t("readiness.artifact.title"),
            detail: t("readiness.artifact.checking")
         };
      }

      if (projectsQuery.isError) {
         return {
            key: "artifact",
            state: "unknown",
            title: t("readiness.artifact.title"),
            detail: t("readiness.artifact.unavailable")
         };
      }

      if (allProjects.length === 0) {
         return null;
      }

      if (artifactQueries.some((query) => query.isLoading)) {
         return {
            key: "artifact",
            state: "loading",
            title: t("readiness.artifact.title"),
            detail: t("readiness.artifact.checking")
         };
      }

      const count = artifactQueries.reduce(
         (total, query) => total + (query.data ?? 0),
         0
      );

      if (count > 0) {
         return {
            key: "artifact",
            state: "ready",
            title: t("readiness.artifact.title"),
            detail: t("readiness.artifact.results", { count })
         };
      }

      if (artifactQueries.some((query) => query.isError)) {
         return {
            key: "artifact",
            state: "unknown",
            title: t("readiness.artifact.title"),
            detail: t("readiness.artifact.unavailable")
         };
      }

      return {
         key: "artifact",
         state: "missing",
         title: t("readiness.artifact.title"),
         detail: t("readiness.artifact.ask")
      };
   })();

   const pythonItem: ReadinessItem | null = hasPythonEnvironment
      ? (() => {
           if (python.isLoading) {
              return {
                 key: "python",
                 state: "loading",
                 title: t("readiness.python.title"),
                 detail: t("readiness.python.checking"),
                 optional: true
              };
           }

           if (python.errorMessage || !python.environment) {
              return {
                 key: "python",
                 state: "unknown",
                 title: t("readiness.python.title"),
                 detail: t("readiness.python.unavailable"),
                 optional: true
              };
           }

           const ready =
              python.environment.available && python.environment.initialized;

           return {
              key: "python",
              state: ready ? "ready" : "missing",
              title: t("readiness.python.title"),
              detail: ready
                 ? t("readiness.python.version", {
                      version: python.environment.pythonVersion
                   })
                 : t("readiness.python.optional"),
              optional: true
           };
        })()
      : null;

   const items = [model, dataItem, artifactItem, pythonItem].filter(
      (item): item is ReadinessItem => item !== null
   );

   return {
      items,
      latestProject: latestProject ?? null,
      needsSetup: items.some(
         (item) => item.state === "missing" && !item.optional
      ),
      modelLabel: model?.state === "ready" ? model.detail : undefined,
      dataLabel: dataItem.state === "ready" ? dataItem.detail : undefined
   };
}
