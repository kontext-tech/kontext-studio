import { InfoCircleOutlined } from "@kontext-tech/icons";
import { formatDateTime, translate, useTranslation } from "@kontext-tech/i18n";
import type {
   CodeExecutionOutput,
   PythonExecutionMode
} from "@kontext-tech/schema";
import { useTheme } from "@kontext-tech/theme";
import { LoadingSpinner } from "@kontext-tech/ui";
import ExecutionRunLink from "@notebook/components/ExecutionRunLink";
import { useNotebookServices } from "@notebook/context/NotebookServiceContext";
import { theme, Tooltip } from "antd";
import React, { useEffect, useState } from "react";

export const CodeBlockOutputs: React.FC<{
   outputs: CodeExecutionOutput[];
   style?: React.CSSProperties;
   isLoading?: boolean;
   executionRunId?: string | null;
   executionMode?: PythonExecutionMode | null;
   lastExecuted?: number | null;
}> = ({
   outputs,
   style,
   isLoading,
   executionRunId,
   executionMode,
   lastExecuted
}) => {
   const { t } = useTranslation("notebook");
   const { token } = theme.useToken();
   const { isDarkMode } = useTheme();
   const { fileSystem, projectId } = useNotebookServices();
   const executionStatusTooltip = executionMode ? (
      <div>
         <div>
            {executionMode === "persisted"
               ? t("codeBlock.executionSaved")
               : t("codeBlock.executionDraft")}
         </div>
         {lastExecuted && (
            <div>
               {t("codeBlock.executedAt", {
                  date: formatDateTime(lastExecuted)
               })}
            </div>
         )}
         {executionRunId && (
            <div>{t("codeBlock.executionRun", { runId: executionRunId })}</div>
         )}
      </div>
   ) : null;

   if (isLoading) {
      return (
         <div style={{ padding: 12, textAlign: "center", ...style }}>
            <LoadingSpinner size="medium" />
         </div>
      );
   }

   if (!outputs || outputs.length === 0) return null;

   return (
      <div
         className="code-block-outputs"
         style={{
            padding: "16px",
            marginTop: "0.15rem",
            backgroundColor: isDarkMode
               ? token.colorFillTertiary
               : token.colorBgLayout,
            borderRadius: "0 0 8px 8px",
            fontFamily:
               '"SF Mono", Monaco, "Cascadia Code", "Roboto Mono", Consolas, monospace',
            fontSize: "13px",
            color: token.colorText,
            lineHeight: 1.5,
            ...style
         }}
      >
         <div
            style={{
               fontSize: "11px",
               textTransform: "uppercase",
               letterSpacing: "0.05em",
               color: token.colorTextSecondary,
               marginBottom: 12,
               fontWeight: 600,
               display: "flex",
               alignItems: "center",
               justifyContent: "space-between",
               gap: 8
            }}
         >
            <span>{t("codeBlock.output")}</span>
            <span
               style={{
                  display: "inline-flex",
                  alignItems: "center",
                  gap: 8
               }}
            >
               <ExecutionRunLink executionRunId={executionRunId} />
               {executionStatusTooltip && (
                  <Tooltip title={executionStatusTooltip}>
                     <span
                        aria-label={t("codeBlock.executionInfo")}
                        style={{
                           display: "inline-flex",
                           alignItems: "center",
                           color: token.colorTextSecondary,
                           cursor: "help",
                           fontSize: 12
                        }}
                     >
                        <InfoCircleOutlined />
                     </span>
                  </Tooltip>
               )}
            </span>
         </div>
         {outputs.map((out, idx) => (
            <div
               key={idx}
               style={{
                  marginBottom: idx === outputs.length - 1 ? 0 : 16,
                  padding: out.type === "text" ? "4px 0" : 0
               }}
            >
               {out.type === "text" && (
                  <div
                     style={{
                        // Preserve stdout/stderr line breaks; wrap very long
                        // tokens (tracebacks, URLs) that cannot fit a line.
                        whiteSpace: "pre-wrap",
                        overflowWrap: "break-word"
                     }}
                  >
                     {out.content}
                  </div>
               )}
               {out.type === "image" && (
                  <div
                     style={{
                        textAlign: "center",
                        background: isDarkMode ? token.colorFillAlter : "#fff",
                        padding: 16,
                        borderRadius: token.borderRadius,
                        border: `1px solid ${token.colorBorderSecondary}`,
                        boxShadow: "0 2px 8px rgba(0,0,0,0.05)"
                     }}
                  >
                     <img
                        src={`data:image/png;base64,${out.content}`}
                        alt={t("codeBlock.executionPlot")}
                        style={{
                           maxWidth: "100%",
                           height: "auto",
                           filter: isDarkMode ? "none" : "none" // We can add filter if needed, but plots are usually fine
                        }}
                     />
                  </div>
               )}
               {out.type === "image_ref" && (
                  <ImageRefOutput
                     fileId={out.fileId}
                     imageUrl={out.imageUrl}
                     projectId={projectId}
                     fileSystem={fileSystem}
                     isDarkMode={isDarkMode}
                  />
               )}
               {out.type === "json" && (
                  <div
                     style={{
                        padding: 12,
                        background: token.colorFillAlter,
                        borderRadius: token.borderRadius,
                        border: `1px solid ${token.colorBorderSecondary}`
                     }}
                  >
                     <pre style={{ margin: 0, whiteSpace: "pre-wrap" }}>
                        {JSON.stringify(JSON.parse(out.content), null, 2)}
                     </pre>
                  </div>
               )}
            </div>
         ))}
      </div>
   );
};

const ImageRefOutput: React.FC<{
   fileId: string;
   imageUrl?: string;
   projectId?: string;
   fileSystem?: ReturnType<typeof useNotebookServices>["fileSystem"];
   isDarkMode: boolean;
}> = ({ fileId, imageUrl, projectId, fileSystem, isDarkMode }) => {
   const { t } = useTranslation("notebook");
   const { token } = theme.useToken();
   const [url, setUrl] = useState<string | null>(imageUrl || null);
   const [error, setError] = useState<string | null>(null);
   const effectiveUrl = !fileId && imageUrl ? imageUrl : url;

   useEffect(() => {
      // If we have a fileId, always prefer downloading via the service to get a blob URL.
      // This ensures authorization headers are included and the image works reliably,
      // as direct URLs to the file service may require authentication.
      if (!fileId && imageUrl) {
         return;
      }

      let mounted = true;
      let objectUrl: string | null = null;

      const load = async () => {
         if (!projectId || !fileSystem?.downloadFile) {
            setError(translate("notebook", "codeBlock.missingProjectId"));
            return;
         }

         try {
            const result = await fileSystem.downloadFile(fileId, projectId);
            if (!result.succeed || !result.data?.blob) {
               throw new Error(
                  translate("notebook", "codeBlock.downloadFailed")
               );
            }
            objectUrl = URL.createObjectURL(result.data.blob);
            if (mounted) {
               setUrl(objectUrl);
            }
         } catch (e: unknown) {
            // Fallback to imageUrl if download fails and it exists
            if (mounted) {
               if (imageUrl) {
                  setUrl(imageUrl);
               } else {
                  setError(e instanceof Error ? e.message : String(e));
               }
            }
         }
      };

      load();

      return () => {
         mounted = false;
         if (objectUrl) {
            URL.revokeObjectURL(objectUrl);
         }
      };
   }, [fileId, fileSystem, projectId, imageUrl]);

   if (error) {
      return (
         <pre
            style={{
               margin: 0,
               whiteSpace: "pre-wrap",
               color: token.colorError
            }}
         >
            {error}
         </pre>
      );
   }

   if (!effectiveUrl) {
      return (
         <div style={{ padding: 12, textAlign: "center" }}>
            {t("codeBlock.loadingImage")}
         </div>
      );
   }

   return (
      <div
         style={{
            textAlign: "center",
            background: isDarkMode ? token.colorFillAlter : "#fff",
            padding: 16,
            borderRadius: token.borderRadius,
            border: `1px solid ${token.colorBorderSecondary}`,
            boxShadow: "0 2px 8px rgba(0,0,0,0.05)"
         }}
      >
         <img
            src={effectiveUrl}
            alt={t("codeBlock.executionPlot")}
            style={{
               maxWidth: "100%",
               height: "auto"
            }}
         />
      </div>
   );
};
