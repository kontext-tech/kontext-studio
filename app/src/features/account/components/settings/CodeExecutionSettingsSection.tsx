import { useCodeExecutionSettings } from "@/hooks/useCodeExecutionSettings";
import { useTranslation } from "@kontext-tech/i18n";
import type { PythonExecutionApprovalMode } from "@kontext-tech/schema";
import { useUiFeedback } from "@kontext-tech/ui";
import { Alert, Card, Flex, Segmented, Space, Spin, Typography } from "antd";

const CodeExecutionSettingsSection = () => {
   const { t } = useTranslation("settings");
   const ui = useUiFeedback();
   const {
      defaultApprovalMode,
      isLoading,
      errorMessage,
      updateDefaultApprovalMode,
      isSaving
   } = useCodeExecutionSettings();

   const approvalOptions: Array<{
      label: string;
      value: PythonExecutionApprovalMode;
   }> = [
      { label: t("codeExecution.askFirst"), value: "always_ask" },
      { label: t("codeExecution.autoExecution"), value: "auto_approve" }
   ];

   const mode: PythonExecutionApprovalMode =
      defaultApprovalMode ?? "always_ask";

   const handleChange = async (value: PythonExecutionApprovalMode) => {
      try {
         await updateDefaultApprovalMode(value);
         ui.success(
            value === "auto_approve"
               ? t("codeExecution.autoSuccess")
               : t("codeExecution.askSuccess")
         );
      } catch (error) {
         ui.error(
            error instanceof Error
               ? error.message
               : t("codeExecution.updateFailed")
         );
      }
   };

   return (
      <Card title={t("codeExecution.title")}>
         {isLoading ? (
            <Flex justify="center" style={{ padding: "24px 0" }}>
               <Spin />
            </Flex>
         ) : (
            <Space orientation="vertical" size={12} style={{ width: "100%" }}>
               {errorMessage && (
                  <Alert type="error" showIcon message={errorMessage} />
               )}
               <Typography.Text type="secondary">
                  {t("codeExecution.defaultHelp")}
               </Typography.Text>
               <Segmented
                  value={mode}
                  options={approvalOptions}
                  disabled={isSaving || Boolean(errorMessage)}
                  onChange={(value) =>
                     void handleChange(value as PythonExecutionApprovalMode)
                  }
               />
               {mode === "always_ask" ? (
                  <Typography.Text type="secondary">
                     {t("codeExecution.askHelp")}
                  </Typography.Text>
               ) : (
                  <Alert
                     type="warning"
                     showIcon
                     message={t("codeExecution.warningMessage")}
                     description={t("codeExecution.warningDescription")}
                  />
               )}
            </Space>
         )}
      </Card>
   );
};

export default CodeExecutionSettingsSection;
