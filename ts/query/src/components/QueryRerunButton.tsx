import { SyncOutlined } from "@kontext-tech/icons";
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

interface RefreshOutcome {
   response: QueryResponse;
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
 * Re-runs the SQL saved with a data table or chart and replaces the backing
 * data in place after confirmation. This is the product's reproducibility
 * promise: the saved query and its result can be re-executed, while the
 * conversation that produced it is never replayed.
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
   const [isRunning, setIsRunning] = useState(false);
   const [outcome, setOutcome] = useState<RefreshOutcome | null>(null);
   const [isOpen, setIsOpen] = useState(false);

   if (!projectId || !sql) {
      return null;
   }

   if (!refresh) {
      return refreshDisabledReason ? (
         <Tooltip title={refreshDisabledReason}>
            <span>
               <Button size={size} type={type} icon={<SyncOutlined />} disabled>
                  Refresh
               </Button>
            </span>
         </Tooltip>
      ) : null;
   }

   const run = async () => {
      setIsRunning(true);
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
            true,
            refresh.chatSessionId,
            undefined,
            undefined,
            {
               existingDataId: refresh.existingDataId,
               storeResultName: refresh.storeResultName
            }
         );
         if (!result) {
            message.error("The query could not be run to refresh this data.");
            return;
         }

         const comparison = compareQueryResult(result, baselineRowCount);
         const persisted = result.success !== false && Boolean(result.dataId);

         if (result.success !== false) {
            if (persisted) {
               try {
                  await refresh.onRefreshed?.(result);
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

         setOutcome({ response: result, comparison, persisted });
         setIsOpen(true);
      } catch (error) {
         message.error(
            `Refresh failed: ${
               error instanceof Error ? error.message : "Unknown error"
            }`
         );
      } finally {
         setIsRunning(false);
      }
   };

   const requestRefresh = () => {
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
         onOk: () => run()
      });
   };

   const repeat = () => {
      setIsOpen(false);
      requestRefresh();
   };

   const comparison = outcome?.comparison ?? null;
   const response = outcome?.response ?? null;
   const failed = response?.success === false;
   const footerNote = failed
      ? "The refresh query failed. Saved data was not changed."
      : outcome && !outcome.persisted
        ? "The query ran, but saved data was not updated."
        : "Re-ran the saved SQL and replaced the saved data.";

   return (
      <>
         <Button
            size={size}
            type={type}
            icon={<SyncOutlined />}
            loading={isRunning}
            onClick={requestRefresh}
         >
            Refresh
         </Button>
         <Modal
            open={isOpen}
            onCancel={() => !isRunning && setIsOpen(false)}
            title={title ? `Refresh: ${title}` : "Refresh saved data"}
            width={900}
            destroyOnHidden
            footer={
               <Flex justify="space-between" align="center" gap={12}>
                  <Text type="secondary" style={{ fontSize: 12 }}>
                     {footerNote}
                  </Text>
                  <Flex gap={8}>
                     <Button onClick={() => setIsOpen(false)}>Close</Button>
                     {failed ? (
                        <Button
                           icon={<SyncOutlined />}
                           loading={isRunning}
                           onClick={repeat}
                        >
                           Refresh again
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
