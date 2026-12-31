import { CodeHighlighter } from "@ant-design/x";
import { useTranslation } from "@kontext-tech/i18n";
import type { Artifact } from "@kontext-tech/schema";
import { Button, Checkbox, Flex, theme, Typography } from "antd";
import React, { useMemo, useState } from "react";
import type {
   PendingPythonApproval,
   PythonExecutionApprovalDecision
} from "../types/chat";

const { Text } = Typography;

export interface PythonApprovalCardProps {
   approval: PendingPythonApproval;
   artifacts?: readonly Artifact[];
   onResolve: (decision: PythonExecutionApprovalDecision) => void;
}

const PythonApprovalCard: React.FC<PythonApprovalCardProps> = ({
   approval,
   artifacts,
   onResolve
}) => {
   const { token } = theme.useToken();
   const { t } = useTranslation("chat");
   const [autoApprove, setAutoApprove] = useState(false);
   const { request } = approval;

   const notebookTitle = useMemo(
      () =>
         request.notebookId
            ? artifacts?.find(
                 (artifact) => artifact.artifactId === request.notebookId
              )?.title
            : undefined,
      [artifacts, request.notebookId]
   );

   const targetLabel =
      request.targetType === "notebook"
         ? notebookTitle
            ? t("approval.notebookTargetNamed", { title: notebookTitle })
            : t("approval.notebookTargetFallback")
         : t("approval.sessionTarget");

   return (
      <div
         data-testid="python-approval-card"
         style={{
            marginTop: token.marginXXS,
            padding: token.paddingSM,
            border: `1px solid ${token.colorBorderSecondary}`,
            borderRadius: token.borderRadiusSM,
            backgroundColor: token.colorBgContainer,
            display: "flex",
            flexDirection: "column",
            gap: token.marginXS
         }}
      >
         <Flex align="center" gap={8} wrap="wrap">
            <Text strong style={{ fontSize: token.fontSizeSM }}>
               {t("approval.title")}
            </Text>
            <Text type="secondary" style={{ fontSize: token.fontSizeSM }}>
               {targetLabel}
            </Text>
         </Flex>
         {request.targetType === "session" && (
            <Text type="secondary" style={{ fontSize: token.fontSizeSM }}>
               {t("approval.sessionDescription")}
            </Text>
         )}
         <CodeHighlighter lang="python" highlightProps={{ wrapLines: true }}>
            {request.code}
         </CodeHighlighter>
         <Checkbox
            checked={autoApprove}
            onChange={(event) => setAutoApprove(event.target.checked)}
            style={{ fontSize: token.fontSizeSM }}
         >
            {t("approval.autoApprove")}
         </Checkbox>
         <Flex justify="end" gap={8}>
            <Button
               size="small"
               onClick={() =>
                  onResolve({
                     approved: false,
                     reason: t("approval.rejectedReason")
                  })
               }
            >
               {t("approval.reject")}
            </Button>
            <Button
               size="small"
               type="primary"
               onClick={() =>
                  onResolve({
                     approved: true,
                     autoApproveFutureRuns: autoApprove
                  })
               }
            >
               {t("approval.approve")}
            </Button>
         </Flex>
      </div>
   );
};

export default PythonApprovalCard;
