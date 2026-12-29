import { useEffect } from "react";
import { useNotebookStore } from "../stores/notebookStore";
import type { NotebookDocument } from "../types/notebook";

export interface UseNotebookInstanceOptions {
   instanceId: string | undefined;
   document: NotebookDocument | null | undefined;
   readonly?: boolean;
   sidebarMode?: "sidebar" | "popup";
}

/**
 * Ensure a dedicated notebook store instance exists for the given id, keep its
 * document and readonly flag in sync with server-side updates, and remove it
 * when the component unmounts or the id changes.
 */
export function useNotebookInstance({
   instanceId,
   document: notebook,
   readonly = false,
   sidebarMode = "sidebar"
}: UseNotebookInstanceOptions): void {
   useEffect(() => {
      if (!notebook || !instanceId) return;

      const store = useNotebookStore.getState();
      const existing = store.getInstanceState(instanceId);
      if (!existing) {
         store.createInstance(instanceId, {
            document: notebook,
            isDarkMode: false,
            readonly,
            sidebarMode
         });
         return;
      }

      const currentDoc = existing.document;
      const isServerUpdate =
         !currentDoc ||
         (notebook.modified && notebook.modified > (currentDoc.modified || 0));

      if (isServerUpdate) {
         store.setDocument(notebook, instanceId);
      }

      if (existing.readonly !== readonly) {
         store.setReadonly(readonly, instanceId);
      }
   }, [instanceId, notebook, readonly, sidebarMode]);

   useEffect(() => {
      if (!instanceId) return;
      return () => useNotebookStore.getState().removeInstance(instanceId);
   }, [instanceId]);
}
