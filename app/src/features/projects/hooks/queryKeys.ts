export const catalogQueryKeys = {
   all: ["catalog"] as const,
   providers: (projectId?: string | null) =>
      [...catalogQueryKeys.all, "providers", projectId ?? ""] as const
};

export const projectDataSummaryQueryKeys = {
   all: (projectId?: string) => ["project", projectId, "data-summary"] as const,
   sourceFiles: (projectId?: string) =>
      [...projectDataSummaryQueryKeys.all(projectId), "source-files"] as const,
   connections: (projectId?: string) =>
      [...projectDataSummaryQueryKeys.all(projectId), "connections"] as const
};
