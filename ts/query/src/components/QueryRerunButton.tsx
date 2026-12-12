import { ReloadOutlined } from "@kontext-tech/icons";
import type { QueryResponse } from "@kontext-tech/schema";
import { TriggerActorType } from "@kontext-tech/schema";
import {
   Alert,
   App,
   Button,
   Flex,
   Modal,
   Typography,
   type ButtonProps
} from "antd";
import React, { useState } from "react";
import { useProjectQuerySessions } from "../hooks";
import {
   compareQueryResult,
   describeQueryResultChange
} from "../utils/queryResultComparison";
import QueryResultsView from "./QueryResultsView";

const { Text } = Typography;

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
}

/**
 * Re-runs the SQL saved with a data table or chart. This is the product's
 * reproducibility promise: the saved query and its result can be re-executed,
 * while the conversation that produced it is never replayed.
 */
const QueryRerunButton: React.FC<QueryRerunButtonProps> = ({
   projectId,
   sql,
   sessionId,
   baselineRowCount,
   title,
   size = "small",
   type = "default"
}) => {
   const { message } = App.useApp();
   const { ensureSession, isSessionReady, executeQuery } =
      useProjectQuerySessions(projectId);
   const [isRunning, setIsRunning] = useState(false);
   const [response, setResponse] = useState<QueryResponse | null>(null);
   const [isOpen, setIsOpen] = useState(false);

   if (!projectId || !sql) {
      return null;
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

         const result = await executeQuery(targetSessionId, sql, {
            type: TriggerActorType.User
         });
         if (!result) {
            message.error("The query could not be re-run.");
            return;
         }
         setResponse(result);
         setIsOpen(true);
      } catch (error) {
         message.error(
            `Re-run failed: ${
               error instanceof Error ? error.message : "Unknown error"
            }`
         );
      } finally {
         setIsRunning(false);
      }
   };

   const comparison = response
      ? compareQueryResult(response, baselineRowCount)
      : null;
   const failed = response?.success === false;

   return (
      <>
         <Button
            size={size}
            type={type}
            icon={<ReloadOutlined />}
            loading={isRunning}
            onClick={run}
         >
            Re-run
         </Button>
         <Modal
            open={isOpen}
            onCancel={() => !isRunning && setIsOpen(false)}
            title={title ? `Re-run: ${title}` : "Re-run query"}
            width={900}
            destroyOnHidden
            footer={
               <Flex justify="space-between" align="center" gap={12}>
                  <Text type="secondary" style={{ fontSize: 12 }}>
                     Re-runs the saved SQL. It does not replay the conversation.
                  </Text>
                  <Flex gap={8}>
                     <Button onClick={() => setIsOpen(false)}>Close</Button>
                     <Button
                        icon={<ReloadOutlined />}
                        loading={isRunning}
                        onClick={run}
                     >
                        Run again
                     </Button>
                  </Flex>
               </Flex>
            }
         >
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
