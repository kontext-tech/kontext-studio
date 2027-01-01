import {
   useJsonFileHelpers,
   type UseFileWorkflowReturn
} from "@kontext-tech/file";
import { translate } from "@kontext-tech/i18n";
import type { FileModel, NotebookDocument } from "@kontext-tech/schema";
import { NotebookDocumentSchema } from "@kontext-tech/schema";
import { useCallback } from "react";
import { NOTEBOOK_FILE_EXTENSION } from "../constants";

type NotebookFileWorkflow = Pick<
   UseFileWorkflowReturn,
   "fetchFile" | "getFileBlob" | "updateFile"
>;

export interface UseNotebookFileHelpersReturn {
   loadNotebook: (
      fileId: string,
      options?: {
         fallbackTitle?: string;
         createEmptyOnParseError?: boolean;
      }
   ) => Promise<{
      notebook: NotebookDocument | null;
      file: FileModel | null;
      error: string | null;
   }>;
   saveNotebook: (
      fileId: string,
      notebook: NotebookDocument,
      name?: string
   ) => Promise<{
      success: boolean;
      file?: FileModel;
   }>;
}

export const useNotebookFileHelpers = (
   fileWorkflow: NotebookFileWorkflow
): UseNotebookFileHelpersReturn => {
   const { loadJsonFile, saveJsonFile } = useJsonFileHelpers(fileWorkflow);

   const loadNotebook = useCallback(
      async (
         fileId: string,
         options?: {
            fallbackTitle?: string;
            createEmptyOnParseError?: boolean;
         }
      ) => {
         const { document, file, error } = await loadJsonFile<NotebookDocument>(
            fileId,
            {
               createFallbackDocument: options?.createEmptyOnParseError
                  ? ({ file: loadedFile }) => ({
                       title:
                          options?.fallbackTitle ||
                          loadedFile?.name ||
                          translate("notebook", "fileHelpers.untitled"),
                       created: Date.now(),
                       modified: Date.now(),
                       blocks: []
                    })
                  : undefined,
               parseErrorMessage: translate(
                  "notebook",
                  "fileHelpers.parseFailed"
               ),
               loadErrorMessage: translate(
                  "notebook",
                  "fileHelpers.loadFailed"
               ),
               parseDocument: (parsed) => NotebookDocumentSchema.parse(parsed)
            }
         );

         return { notebook: document, file, error };
      },
      [loadJsonFile]
   );

   const saveNotebook = useCallback(
      async (fileId: string, notebook: NotebookDocument, name?: string) => {
         return saveJsonFile(fileId, notebook, {
            documentName: name,
            fallbackName:
               notebook.title ||
               translate("notebook", "fileHelpers.untitledNotebook"),
            extension: NOTEBOOK_FILE_EXTENSION
         });
      },
      [saveJsonFile]
   );

   return {
      loadNotebook,
      saveNotebook
   };
};
