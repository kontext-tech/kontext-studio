import { SyncOutlined } from "@kontext-tech/icons";
import { formatNumber, Trans, useTranslation } from "@kontext-tech/i18n";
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
   const { t } = useTranslation("query");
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
                  {t("rerun.refresh")}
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
            const session = await ensureSession({
               sessionName: t("rerun.sessionName")
            });
            targetSessionId = session?.id ?? null;
         }
         if (!targetSessionId) {
            message.error(t("rerun.couldNotOpenSession"));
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
            message.error(t("rerun.couldNotRun"));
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
                  message.warning(t("rerun.viewNotRefreshed"));
               }
            } else {
               message.warning(t("rerun.savedNotUpdated"));
            }
         }

         setOutcome({ response: result, comparison, persisted });
         setIsOpen(true);
      } catch (error) {
         message.error(
            t("rerun.refreshFailed", {
               message:
                  error instanceof Error
                     ? error.message
                     : t("rerun.unknownError")
            })
         );
      } finally {
         setIsRunning(false);
      }
   };

   const requestRefresh = () => {
      modal.confirm({
         title: t("rerun.confirmTitle"),
         content: (
            <div>
               <Paragraph style={{ marginBottom: 8 }}>
                  <Trans
                     ns="query"
                     i18nKey="rerun.confirmBody"
                     values={{ title: title ?? t("rerun.thisFile") }}
                     components={{ strong: <strong /> }}
                  />
               </Paragraph>
               <Paragraph style={{ marginBottom: 0 }}>
                  {typeof baselineRowCount === "number"
                     ? `${t("rerun.savedResult", {
                          count: baselineRowCount,
                          formattedCount: formatNumber(baselineRowCount)
                       })} `
                     : ""}
                  {t("rerun.previousRows")}
               </Paragraph>
            </div>
         ),
         okText: t("rerun.refreshData"),
         cancelText: t("rerun.cancel"),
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
      ? t("rerun.footerFailed")
      : outcome && !outcome.persisted
        ? t("rerun.savedNotUpdated")
        : t("rerun.footerSuccess");

   return (
      <>
         <Button
            size={size}
            type={type}
            icon={<SyncOutlined />}
            loading={isRunning}
            onClick={requestRefresh}
         >
            {t("rerun.refresh")}
         </Button>
         <Modal
            open={isOpen}
            onCancel={() => !isRunning && setIsOpen(false)}
            title={
               title
                  ? t("rerun.modalTitleWithTitle", { title })
                  : t("rerun.modalTitle")
            }
            width={900}
            destroyOnHidden
            footer={
               <Flex justify="space-between" align="center" gap={12}>
                  <Text type="secondary" style={{ fontSize: 12 }}>
                     {footerNote}
                  </Text>
                  <Flex gap={8}>
                     <Button onClick={() => setIsOpen(false)}>
                        {t("rerun.close")}
                     </Button>
                     {failed ? (
                        <Button
                           icon={<SyncOutlined />}
                           loading={isRunning}
                           onClick={repeat}
                        >
                           {t("rerun.refreshAgain")}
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
                  title={t("rerun.updatedInPlace")}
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
               <Text type="secondary">{t("rerun.running")}</Text>
            )}
         </Modal>
      </>
   );
};

export default QueryRerunButton;
