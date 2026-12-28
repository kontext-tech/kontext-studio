import { useTranslation } from "@kontext-tech/i18n";
import { Alert, Button, Result, Typography } from "antd";
import { Component, type ErrorInfo, type ReactNode } from "react";

const { Paragraph, Text } = Typography;

interface Props {
   children: ReactNode;
}

interface State {
   hasError: boolean;
   error: Error | null;
   errorInfo: ErrorInfo | null;
}

const PageErrorFallback = ({
   error,
   onReload
}: {
   error: Error | null;
   onReload: () => void;
}) => {
   const { t } = useTranslation("common");

   return (
      <div style={{ padding: "40px", maxWidth: "800px", margin: "0 auto" }}>
         <Result
            status="error"
            title={t("errorBoundary.title")}
            subTitle={t("errorBoundary.subtitle")}
            extra={[
               <Button type="primary" key="reload" onClick={onReload}>
                  {t("errorBoundary.reload")}
               </Button>,
               <Button key="back" onClick={() => window.history.back()}>
                  {t("errorBoundary.goBack")}
               </Button>
            ]}
         >
            <div className="desc">
               <Paragraph>
                  <Text strong style={{ fontSize: 16 }}>
                     {t("errorBoundary.technicalDetails")}
                  </Text>
               </Paragraph>
               <Alert
                  title={error?.message || t("errorBoundary.unknownError")}
                  type="error"
                  showIcon
                  banner
                  style={{ marginBottom: "16px" }}
               />
               <Paragraph>
                  <Text type="secondary">
                     {t("errorBoundary.contactSupport")}
                  </Text>
               </Paragraph>
            </div>
         </Result>
      </div>
   );
};

class PageErrorBoundary extends Component<Props, State> {
   public state: State = {
      hasError: false,
      error: null,
      errorInfo: null
   };

   public static getDerivedStateFromError(error: Error): State {
      return { hasError: true, error, errorInfo: null };
   }

   public componentDidCatch(error: Error, errorInfo: ErrorInfo) {
      this.setState({
         error,
         errorInfo
      });
      console.error("Uncaught error:", error, errorInfo);
   }

   private handleReload = () => {
      window.location.reload();
   };

   public render() {
      if (this.state.hasError) {
         return (
            <PageErrorFallback
               error={this.state.error}
               onReload={this.handleReload}
            />
         );
      }

      return this.props.children;
   }
}

export default PageErrorBoundary;
