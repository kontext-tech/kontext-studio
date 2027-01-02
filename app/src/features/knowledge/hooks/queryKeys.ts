export const knowledgeQueryKeys = {
   all: (projectId: string) => ["knowledge", projectId] as const,
   concepts: (projectId: string) =>
      [...knowledgeQueryKeys.all(projectId), "concepts"] as const,
   concept: (projectId: string, conceptId: string) =>
      [...knowledgeQueryKeys.all(projectId), "concept", conceptId] as const
};
