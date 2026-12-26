import type { Artifact, ProjectModel } from "@kontext-tech/schema";

export interface ChatNavigationAdapter {
   onSessionCreated: (params: {
      project: ProjectModel;
      sessionId: string;
      initialMessage: string;
   }) => void | Promise<void>;
}

export interface ChatArtifactRenderParams {
   artifact: Artifact;
   onTitleChange: (title: string) => void;
}
