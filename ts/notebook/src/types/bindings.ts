import type { CodeExecutionOutput, DataTable } from "@kontext-tech/schema";

interface BindingError {
   messages: string[];
}

interface BindingResult<T> {
   succeed: boolean;
   data?: T;
   error?: BindingError;
}

export interface CodeExecutionResult {
   status: "success" | "error";
   outputs: CodeExecutionOutput[];
   error?: string;
   executionRunId?: string;
   executionMode?: "draft" | "persisted";
   executionTimeMs?: number;
}

export interface CellExecutionContext {
   notebookId?: string;
   blockId?: string;
}

export interface CellExecutionResult {
   status: "success" | "error";
   output?: unknown;
   error?: string;
   executionRunId?: string;
   executionMode?: "draft" | "persisted";
   executionTimeMs?: number;
}

export interface CodeExecutionEngine {
   execute(
      code: string,
      context?: CellExecutionContext,
      language?: string
   ): Promise<CodeExecutionResult>;
   executeCell?(
      language: string,
      code: string,
      context?: CellExecutionContext
   ): Promise<CellExecutionResult>;
   /**
    * Request cancellation of the run currently executing for this cell.
    * Returns true when a matching in-flight run was found and cancelled.
    */
   cancelExecution?(context?: CellExecutionContext): Promise<boolean>;
}

export interface FileSystemBinding {
   uploadImage(
      fileOrProjectId: File | Blob | string,
      file?: File | Blob
   ): Promise<BindingResult<{ url: string }> | string>;
   getFileUrl(fileId: string): string | Promise<string>;
   getInlineData?(
      fileId: string,
      projectId?: string
   ): Promise<BindingResult<DataTable>>;
   downloadFile?(
      fileId: string,
      projectId?: string,
      onProgress?: (progress: number) => void
   ): Promise<BindingResult<{ blob: Blob; filename?: string }>>;
}
