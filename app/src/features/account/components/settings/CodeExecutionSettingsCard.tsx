import { useCodeExecutionSettings } from "@/hooks/useCodeExecutionSettings";
import type { PythonExecutionApprovalMode } from "@kontext-tech/schema";
import { useUiFeedback } from "@kontext-tech/ui";
import { Alert, Card, Flex, Segmented, Space, Spin, Typography } from "antd";

const APPROVAL_OPTIONS: Array<{
   label: string;
   value: PythonExecutionApprovalMode;
}> = [
   { label: "Ask first", value: "always_ask" },
   { label: "Auto execution", value: "auto_approve" }
];

const CodeExecutionSettingsCard = () => {
   const ui = useUiFeedback();
   const {
      defaultApprovalMode,
      isLoading,
      errorMessage,
      updateDefaultApprovalMode,
      isSaving
   } = useCodeExecutionSettings();

   const mode: PythonExecutionApprovalMode =
      defaultApprovalMode ?? "always_ask";

   const handleChange = async (value: PythonExecutionApprovalMode) => {
      try {
         await updateDefaultApprovalMode(value);
         ui.success(
            value === "auto_approve"
               ? "New chats will run Python without asking"
               : "New chats will ask before running Python"
         );
      } catch (error) {
         ui.error(
            error instanceof Error
               ? error.message
               : "Could not update code execution settings"
         );
      }
   };

   return (
      <Card title="Code execution">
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
                  Default for new chats. Each chat can change it in the
                  composer.
               </Typography.Text>
               <Segmented
                  value={mode}
                  options={APPROVAL_OPTIONS}
                  disabled={isSaving || Boolean(errorMessage)}
                  onChange={(value) =>
                     void handleChange(value as PythonExecutionApprovalMode)
                  }
               />
               {mode === "always_ask" ? (
                  <Typography.Text type="secondary">
                     The agent asks before running Python.
                  </Typography.Text>
               ) : (
                  <Alert
                     type="warning"
                     showIcon
                     message="Python runs without asking"
                     description="The agent can run code it writes in the managed Python environment."
                  />
               )}
            </Space>
         )}
      </Card>
   );
};

export default CodeExecutionSettingsCard;
