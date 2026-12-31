import type { PendingPythonExecutionRequest } from "@kontext-tech/schema";
import { Checkbox, Flex, theme, Typography } from "antd";
import { useTranslation } from "@kontext-tech/i18n";
import { useUiApp } from "@kontext-tech/ui";
import React from "react";
import type { PythonExecutionApprovalDecision } from "../types/chat";

export type { PythonExecutionApprovalDecision } from "../types/chat";

const { useToken } = theme;

/**
 * Modal-driven approval resolver for Python execution requests.
 *
 * Returns a stable callback suitable for `useChat`'s
 * `requestPythonExecutionApproval` option so any single `useChat` instance
 * (page-level or component-level) can obtain an approval decision.
 */
export function usePythonExecutionApprovalModal(): (
   request: PendingPythonExecutionRequest
) => Promise<PythonExecutionApprovalDecision> {
   const { token } = useToken();
   const { modal } = useUiApp();
   const { t } = useTranslation("chat");

   return React.useCallback(
      (request: PendingPythonExecutionRequest) =>
         new Promise<PythonExecutionApprovalDecision>((resolve) => {
            let autoApproveFutureRuns = false;
            modal.confirm({
               title: t("approval.title"),
               okText: t("approval.approve"),
               cancelText: t("approval.reject"),
               width: 720,
               content: (
                  <Flex vertical gap="middle">
                     <Typography.Text type="secondary">
                        {request.targetType === "notebook"
                           ? t("approval.notebookTarget", {
                                blockId:
                                   request.blockId ||
                                   t("approval.unknownBlock"),
                                notebookId:
                                   request.notebookId ||
                                   t("approval.unknownNotebook")
                             })
                           : t("approval.sessionTarget")}
                     </Typography.Text>
                     {request.targetType === "session" && (
                        <Typography.Text type="secondary">
                           {t("approval.sessionDescription")}
                        </Typography.Text>
                     )}
                     <pre
                        style={{
                           margin: 0,
                           padding: 12,
                           maxHeight: 320,
                           overflow: "auto",
                           whiteSpace: "pre-wrap",
                           background: token.colorFillAlter,
                           borderRadius: token.borderRadius
                        }}
                     >
                        {request.code}
                     </pre>
                     <Checkbox
                        onChange={(event) => {
                           autoApproveFutureRuns = event.target.checked;
                        }}
                     >
                        {t("approval.autoApprove")}
                     </Checkbox>
                  </Flex>
               ),
               onOk: () => {
                  resolve({ approved: true, autoApproveFutureRuns });
               },
               onCancel: () => {
                  resolve({
                     approved: false,
                     reason: t("approval.rejectedReason")
                  });
               }
            });
         }),
      [modal, t, token.colorFillAlter, token.borderRadius]
   );
}
