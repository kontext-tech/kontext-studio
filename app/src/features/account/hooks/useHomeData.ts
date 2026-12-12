import { useProjectDataSummary } from "@/features/projects/hooks/useProjectDataSummary";
import { useApiErrorHandler } from "@/hooks/useApiErrorHandler";
import { usePythonEnvironment } from "@/hooks/usePythonEnvironment";
import { useDataService, useService } from "@kontext-tech/app-runtime/hooks";
import { ChatService, ModelProviderService } from "@kontext-tech/chat";
import { useFileService } from "@kontext-tech/file";
import {
   SiteFeature,
   type ChatSessionModel,
   type FileFormatType,
   type ModelConnection,
   type ProjectModel
} from "@kontext-tech/schema";
import { useSiteConfigStore } from "@kontext-tech/site";
import { useQuery } from "@tanstack/react-query";
import { useMemo } from "react";

export type ReadinessState = "loading" | "ready" | "missing" | "unknown";

export interface RecentChat {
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
            .slice(0, 3),
      [projects]
   );

   const projectKey = recentProjects.map((project) => project.id).join("|");

   const query = useQuery<RecentChat[]>({
      queryKey: ["home", "recent-chats", projectKey],
      enabled: recentProjects.length > 0,
      staleTime: 30_000,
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
 * Data and first-output checks follow the most recently touched project.
 */
export function useWorkspaceReadiness(projects: ProjectModel[] = []) {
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
   const fileService = useFileService(apiErrorHandler);

   const latestProject = useMemo(
      () =>
         [...projects].sort(
            (a, b) => projectTimestamp(b) - projectTimestamp(a)
         )[0],
      [projects]
   );
   const projectId = latestProject?.id;
   const dataSummary = useProjectDataSummary(projectId);

   const modelsQuery = useQuery<ModelConnection[]>({
      queryKey: ["home", "model-connections"],
      enabled: hasModelConnections,
      staleTime: 30_000,
      queryFn: async () => {
         const response = await modelProviderService.getModelProviders();
         if (!response.succeed || !response.data) {
            throw new Error("Failed to load model providers");
         }
         return response.data;
      }
   });

   const artifactsQuery = useQuery<number>({
      queryKey: ["home", "readiness", "artifacts", projectId],
      enabled: Boolean(projectId),
      staleTime: 30_000,
      queryFn: async () => {
         if (!projectId) {
            throw new Error("No project to check");
         }
         const response = await fileService.getPaginatedFiles(
            projectId,
            1,
            1,
            undefined,
            ARTIFACT_FILE_TYPES
         );
         if (!response.succeed || !response.data) {
            throw new Error("Failed to load project outputs");
         }
         return response.data.totalCount;
      }
   });

   const python = usePythonEnvironment({ enabled: hasPythonEnvironment });

   const model: ReadinessItem | null = hasModelConnections
      ? (() => {
           if (modelsQuery.isLoading) {
              return {
                 key: "model",
                 state: "loading",
                 title: "AI model",
                 detail: "Checking connections..."
              };
           }

           if (modelsQuery.isError) {
              return {
                 key: "model",
                 state: "unknown",
                 title: "AI model",
                 detail: "Status unavailable"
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
              title: "AI model",
              detail: preferred
                 ? preferred.displayName
                 : "Connect an AI model to start chatting"
           };
        })()
      : null;

   const dataItem: ReadinessItem = (() => {
      if (!projectId) {
         return {
            key: "data",
            state: "missing",
            title: "Data",
            detail: "Create a project, then add a file or connect a database"
         };
      }

      if (dataSummary.isLoading) {
         return {
            key: "data",
            state: "loading",
            title: "Data",
            detail: "Checking the latest project..."
         };
      }

      if (dataSummary.isError) {
         return {
            key: "data",
            state: "unknown",
            title: "Data",
            detail: "Status unavailable"
         };
      }

      if (dataSummary.fileCount > 0) {
         return {
            key: "data",
            state: "ready",
            title: "Data",
            detail: `${dataSummary.fileCount} ${
               dataSummary.fileCount === 1 ? "file" : "files"
            } in ${latestProject?.projectName}`
         };
      }

      if (dataSummary.externalSourceCount > 0) {
         return {
            key: "data",
            state: "ready",
            title: "Data",
            detail: `${dataSummary.externalSourceCount} external ${
               dataSummary.externalSourceCount === 1 ? "source" : "sources"
            } connected`
         };
      }

      return {
         key: "data",
         state: "missing",
         title: "Data",
         detail: "Add a file or connect a database"
      };
   })();

   const artifactItem: ReadinessItem | null = projectId
      ? (() => {
           if (artifactsQuery.isLoading) {
              return {
                 key: "artifact",
                 state: "loading",
                 title: "First output",
                 detail: "Checking saved results..."
              };
           }

           if (artifactsQuery.isError) {
              return {
                 key: "artifact",
                 state: "unknown",
                 title: "First output",
                 detail: "Status unavailable"
              };
           }

           const count = artifactsQuery.data ?? 0;

           return {
              key: "artifact",
              state: count > 0 ? "ready" : "missing",
              title: "First output",
              detail:
                 count > 0
                    ? `${count} saved ${count === 1 ? "result" : "results"}`
                    : "Ask a question and keep the chart, table, or notebook"
           };
        })()
      : null;

   const pythonItem: ReadinessItem | null = hasPythonEnvironment
      ? (() => {
           if (python.isLoading) {
              return {
                 key: "python",
                 state: "loading",
                 title: "Analysis tools",
                 detail: "Checking environment...",
                 optional: true
              };
           }

           if (python.errorMessage || !python.environment) {
              return {
                 key: "python",
                 state: "unknown",
                 title: "Analysis tools",
                 detail: "Status unavailable",
                 optional: true
              };
           }

           const ready =
              python.environment.available && python.environment.initialized;

           return {
              key: "python",
              state: ready ? "ready" : "missing",
              title: "Analysis tools",
              detail: ready
                 ? `Python ${python.environment.pythonVersion}`
                 : "Optional — prepare before running Python blocks",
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
      dataLabel: dataItem.state === "ready" ? dataItem.detail : undefined,
      pythonLabel: pythonItem?.state === "ready" ? pythonItem.detail : undefined
   };
}
