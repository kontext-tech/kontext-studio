import { EyeOutlined, ReloadOutlined, SyncOutlined } from "@kontext-tech/icons";
import type { QueryResponse } from "@kontext-tech/schema";
import { TriggerActorType } from "@kontext-tech/schema";
import {
   Alert,
   App,
   Button,
   Flex,
   Modal,
   Tooltip,
   Typography,
   type ButtonProps
} from "antd";
import React, { useState } from "react";
import { useProjectQuerySessions } from "../hooks";
import {
   compareQueryResult,
   describeQueryResultChange,
   type QueryResultComparison
} from "../utils/queryResultComparison";
import QueryResultsView from "./QueryResultsView";

const { Text, Paragraph } = Typography;

type RunMode = "preview" | "refresh";

interface RunOutcome {
   response: QueryResponse;
   mode: RunMode;
   comparison: QueryResultComparison;
   persisted: boolean;
}

export interface QueryRerunRefreshTarget {
   /** Existing data table file to overwrite in place. */
   existingDataId: string;
   /** Optional chat session to preserve on the refreshed artifact. */
   chatSessionId?: string;
   /** Optional name for the stored result; omit to keep the file's title. */
   storeResultName?: string;
   /** Called after the query succeeds and the file has been updated. */
   onRefreshed?: (response: QueryResponse) => void | Promise<void>;
}

export interface QueryRerunButtonProps {
   /** Project the saved query belongs to. Without it no action is rendered. */
   projectId?: string;
   /** SQL saved with the artifact. Without it no action is rendered. */
   sql?: string | null;
   /** Query session that originally produced the artifact, when still open. */
   sessionId?: string | null;
   /** Row count recorded when the artifact was saved, for comparison. */
   baselineRowCount?: number | null;
   /** Artifact title used in the result dialog. */
   title?: string;
   size?: ButtonProps["size"];
   type?: ButtonProps["type"];
   /** Enables in-place refresh against an existing saved data table. */
   refresh?: QueryRerunRefreshTarget;
   /** Shown as a tooltip when refresh is unavailable for this artifact. */
   refreshDisabledReason?: string;
}

/**
 * Re-runs the SQL saved with a data table or chart. This is the product's
 * reproducibility promise: the saved query and its result can be re-executed,
 * while the conversation that produced it is never replayed. Preview leaves
 * saved data untouched; Refresh rewrites the backing data table in place.
 */
const QueryRerunButton: React.FC<QueryRerunButtonProps> = ({
   projectId,
   sql,
   sessionId,
   baselineRowCount,
   title,
   size = "small",
   type = "default",
   refresh,
   refreshDisabledReason
}) => {
   const { message, modal } = App.useApp();
   const { ensureSession, isSessionReady, executeQuery } =
      useProjectQuerySessions(projectId);
   const [runningMode, setRunningMode] = useState<RunMode | null>(null);
   const [outcome, setOutcome] = useState<RunOutcome | null>(null);
   const [isOpen, setIsOpen] = useState(false);
   const isRunning = runningMode !== null;

   if (!projectId || !sql) {
      return null;
   }

   const run = async (mode: RunMode) => {
      const refreshTarget = mode === "refresh" ? refresh : undefined;
      if (mode === "refresh" && !refreshTarget) {
         return;
      }

      setRunningMode(mode);
      try {
         let targetSessionId =
            sessionId && isSessionReady(sessionId) ? sessionId : null;
         if (!targetSessionId) {
            const session = await ensureSession({ sessionName: "Re-run" });
            targetSessionId = session?.id ?? null;
         }
         if (!targetSessionId) {
            message.error("Could not open a query session to re-run this.");
            return;
         }

         const result = await executeQuery(
            targetSessionId,
            sql,
            { type: TriggerActorType.User },
            undefined,
            undefined,
            mode === "refresh",
            refreshTarget?.chatSessionId,
            undefined,
            undefined,
            refreshTarget
               ? {
                    existingDataId: refreshTarget.existingDataId,
                    storeResultName: refreshTarget.storeResultName
                 }
               : undefined
         );
         if (!result) {
            message.error(
               mode === "refresh"
                  ? "The query could not be run to refresh this data."
                  : "The query could not be re-run."
            );
            return;
         }

         const comparison = compareQueryResult(result, baselineRowCount);
         const persisted =
            mode === "refresh" &&
            result.success !== false &&
            Boolean(result.dataId);

         if (mode === "refresh" && result.success !== false) {
            if (persisted) {
               try {
                  await refreshTarget?.onRefreshed?.(result);
               } catch (refreshError) {
                  console.error(
                     "Failed to refresh artifact view:",
                     refreshError
                  );
                  message.warning(
                     "Saved data was updated, but the view could not be refreshed automatically."
                  );
               }
            } else {
               message.warning(
                  "The query ran, but the saved data was not updated."
               );
            }
         }

         setOutcome({ response: result, mode, comparison, persisted });
         setIsOpen(true);
      } catch (error) {
         message.error(
            `${mode === "refresh" ? "Refresh" : "Preview"} failed: ${
               error instanceof Error ? error.message : "Unknown error"
            }`
         );
      } finally {
         setRunningMode(null);
      }
   };

   const requestRefresh = () => {
      if (!refresh) return;
      modal.confirm({
         title: "Refresh saved data?",
         content: (
            <div>
               <Paragraph style={{ marginBottom: 8 }}>
                  Re-runs the saved SQL and replaces the data in{" "}
                  <strong>{title ?? "this file"}</strong> in place. Links to the
                  file stay valid.
               </Paragraph>
               <Paragraph style={{ marginBottom: 0 }}>
                  {typeof baselineRowCount === "number"
                     ? `Saved result: ${baselineRowCount.toLocaleString()} row${
                          baselineRowCount === 1 ? "" : "s"
                       }. `
                     : ""}
                  Previous rows are overwritten and not versioned.
               </Paragraph>
            </div>
         ),
         okText: "Refresh data",
         cancelText: "Cancel",
         onOk: () => run("refresh")
      });
   };

   const repeat = () => {
      if (!outcome) return;
      if (outcome.mode === "refresh") {
         setIsOpen(false);
         requestRefresh();
         return;
      }
      void run("preview");
   };

   const comparison = outcome?.comparison ?? null;
   const response = outcome?.response ?? null;
   const failed = response?.success === false;

   return (
      <>
         <Flex align="center" gap={4}>
            <Button
               size={size}
               type={type}
               icon={<EyeOutlined />}
               loading={runningMode === "preview"}
               disabled={isRunning && runningMode !== "preview"}
               onClick={() => run("preview")}
            >
               Preview
            </Button>
            {refresh ? (
               <Button
                  size={size}
                  type={type}
                  icon={<SyncOutlined />}
                  loading={runningMode === "refresh"}
                  disabled={isRunning && runningMode !== "refresh"}
                  onClick={requestRefresh}
               >
                  Refresh
               </Button>
            ) : refreshDisabledReason ? (
               <Tooltip title={refreshDisabledReason}>
                  <span>
                     <Button
                        size={size}
                        type={type}
                        icon={<SyncOutlined />}
                        disabled
                     >
                        Refresh
                     </Button>
                  </span>
               </Tooltip>
            ) : null}
         </Flex>
         <Modal
            open={isOpen}
            onCancel={() => !isRunning && setIsOpen(false)}
            title={
               outcome?.mode === "refresh"
                  ? title
                     ? `Refresh: ${title}`
                     : "Refresh saved data"
                  : title
                    ? `Preview: ${title}`
                    : "Preview query"
            }
            width={900}
            destroyOnHidden
            footer={
               <Flex justify="space-between" align="center" gap={12}>
                  <Text type="secondary" style={{ fontSize: 12 }}>
                     {outcome?.mode === "refresh"
                        ? "Re-ran the saved SQL and replaced the saved data."
                        : "Runs the saved SQL without changing the saved data."}
                  </Text>
                  <Flex gap={8}>
                     <Button onClick={() => setIsOpen(false)}>Close</Button>
                     {outcome?.mode === "preview" || failed ? (
                        <Button
                           icon={
                              outcome?.mode === "refresh" ? (
                                 <SyncOutlined />
                              ) : (
                                 <ReloadOutlined />
                              )
                           }
                           loading={isRunning}
                           onClick={repeat}
                        >
                           {outcome?.mode === "refresh"
                              ? "Refresh again"
                              : "Preview again"}
                        </Button>
                     ) : null}
                  </Flex>
               </Flex>
            }
         >
            {outcome?.persisted && (
               <Alert
                  type="success"
                  showIcon
                  title="Saved data updated in place."
                  style={{ marginBottom: 16 }}
               />
            )}
            {response && !failed && comparison && (
               <Alert
                  type={comparison.change === "changed" ? "warning" : "info"}
                  showIcon
                  title={describeQueryResultChange(comparison)}
                  style={{ marginBottom: 16 }}
               />
            )}
            {response ? (
               <QueryResultsView response={response} loading={isRunning} />
            ) : (
               <Text type="secondary">Running the saved query…</Text>
            )}
         </Modal>
      </>
   );
};

export default QueryRerunButton;
