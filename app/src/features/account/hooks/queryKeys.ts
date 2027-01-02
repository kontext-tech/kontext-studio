export const homeQueryKeys = {
   all: ["home"] as const,
   recentChats: (projectKey: string) =>
      ["home", "recent-chats", projectKey] as const,
   modelConnections: ["home", "model-connections"] as const,
   readiness: {
      projects: ["home", "readiness", "projects"] as const,
      artifacts: (projectId: string) =>
         ["home", "readiness", "artifacts", projectId] as const
   }
};
