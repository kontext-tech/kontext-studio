import { translate } from "@kontext-tech/i18n";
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
            <div
               style={{ padding: "40px", maxWidth: "800px", margin: "0 auto" }}
            >
               <Result
                  status="error"
                  title={translate("common", "errorBoundary.title")}
                  subTitle={translate("common", "errorBoundary.subtitle")}
                  extra={[
                     <Button
                        type="primary"
                        key="reload"
                        onClick={this.handleReload}
                     >
                        {translate("common", "errorBoundary.reload")}
                     </Button>,
                     <Button key="back" onClick={() => window.history.back()}>
                        {translate("common", "errorBoundary.goBack")}
                     </Button>
                  ]}
               >
                  <div className="desc">
                     <Paragraph>
                        <Text strong style={{ fontSize: 16 }}>
                           {translate(
                              "common",
                              "errorBoundary.technicalDetails"
                           )}
                        </Text>
                     </Paragraph>
                     <Alert
                        title={
                           this.state.error?.message ||
                           translate("common", "errorBoundary.unknownError")
                        }
                        type="error"
                        showIcon
                        banner
                        style={{ marginBottom: "16px" }}
                     />
                     <Paragraph>
                        <Text type="secondary">
                           {translate("common", "errorBoundary.contactSupport")}
                        </Text>
                     </Paragraph>
                  </div>
               </Result>
            </div>
         );
      }

      return this.props.children;
   }
}

export default PageErrorBoundary;
