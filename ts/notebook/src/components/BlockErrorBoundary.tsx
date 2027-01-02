import { BugOutlined, ReloadOutlined } from "@kontext-tech/icons";
import { translate, useTranslation } from "@kontext-tech/i18n";
import { Alert, Button, Typography } from "antd";
import React, { type ErrorInfo } from "react";
import { ErrorBoundary, type FallbackProps } from "react-error-boundary";

const { Text, Paragraph } = Typography;

interface BlockErrorBoundaryProps {
   children: React.ReactNode;
   blockId?: string;
   blockType?: string;
   onRetry?: () => void;
   /** Whether to show detailed error information (dev mode) */
   showDetails?: boolean;
}

const getBlockTypeLabel = (blockType?: string): string => {
   if (!blockType) {
      return translate("notebook", "errors.blockFallback");
   }

   return translate("notebook", `errors.blockTypes.${blockType}`, {
      defaultValue: blockType
   });
};

const getErrorMessage = (error: unknown, blockType?: string): string => {
   if (!error) {
      return translate("notebook", "errors.unexpected");
   }

   const message = error instanceof Error ? error.message : String(error);
   const blockTypeLabel = getBlockTypeLabel(blockType);

   // Provide user-friendly messages for common errors
   if (message.includes("Maximum update depth exceeded")) {
      return translate("notebook", "errors.renderingLoop", {
         blockType: blockTypeLabel
      });
   }

   if (message.includes("Cannot read properties of undefined")) {
      return translate("notebook", "errors.missingData", {
         blockType: blockTypeLabel
      });
   }

   if (message.includes("Network")) {
      return translate("notebook", "errors.network", {
         blockType: blockTypeLabel
      });
   }

   if (process.env.NODE_ENV === "development") {
      return message;
   }

   return translate("notebook", "errors.generic", {
      blockType: blockTypeLabel
   });
};

const BlockErrorBoundaryFallback: React.FC<
   FallbackProps & {
      blockId?: string;
      blockType?: string;
      showDetails?: boolean;
   }
> = ({
   error,
   resetErrorBoundary,
   blockId,
   blockType,
   showDetails: showDetailsProp
}) => {
   const { t } = useTranslation("notebook");
   const errorMessage = getErrorMessage(error, blockType);
   const showDetails =
      showDetailsProp || process.env.NODE_ENV === "development";

   return (
      <Alert
         icon={<BugOutlined />}
         type="error"
         message={t("errors.blockTitle", { id: String(blockId) })}
         description={
            <div>
               <Paragraph
                  style={{
                     marginBottom: showDetails ? "12px" : "8px"
                  }}
               >
                  {errorMessage}
               </Paragraph>

               {showDetails && !!error && (
                  <div style={{ marginBottom: "12px" }}>
                     <Text
                        style={{
                           fontSize: "11px",
                           display: "block",
                           wordBreak: "break-all"
                        }}
                     >
                        {error instanceof Error ? error.stack : String(error)}
                     </Text>
                  </div>
               )}

               <div
                  style={{
                     display: "flex",
                     gap: "8px",
                     alignItems: "center"
                  }}
               >
                  <Button
                     type="primary"
                     icon={<ReloadOutlined />}
                     onClick={resetErrorBoundary}
                  >
                     {t("errors.retry")}
                  </Button>
               </div>
            </div>
         }
      />
   );
};

/**
 * Error Boundary component for graceful error handling in notebook blocks.
 * Prevents individual block errors from crashing the entire editor.
 */
const BlockErrorBoundary: React.FC<BlockErrorBoundaryProps> = ({
   children,
   blockId,
   blockType,
   onRetry,
   showDetails
}) => {
   const logError = (error: unknown, info: ErrorInfo) => {
      console.error(`[BlockErrorBoundary] Error caught:`, {
         blockId,
         blockType,
         error: error instanceof Error ? error.message : String(error),
         stack: error instanceof Error ? error.stack : undefined,
         componentStack: info.componentStack
      });
   };

   return (
      <ErrorBoundary
         FallbackComponent={(props) => (
            <BlockErrorBoundaryFallback
               {...props}
               blockId={blockId}
               blockType={blockType}
               showDetails={showDetails}
            />
         )}
         onReset={onRetry}
         onError={logError}
      >
         {children}
      </ErrorBoundary>
   );
};

export default BlockErrorBoundary;
