import { LoadingSpinner } from "@kontext-tech/ui";
import QueryResultsView from "@kontext-tech/query/query-results";
import { useTranslation } from "@kontext-tech/i18n";
import { DatabaseOutlined, PlayCircleOutlined } from "@kontext-tech/icons";
import { Alert, Button, Drawer, Splitter, Tabs, Typography, theme } from "antd";
import React, { lazy, Suspense } from "react";
import ExecutionRunLink from "../ExecutionRunLink";

const LazySqlEditor = lazy(() => import("@kontext-tech/query/sql-editor"));
const { Text } = Typography;

type QueryResultsResponse = React.ComponentProps<
   typeof QueryResultsView
>["response"];
type ResultTable = QueryResultsResponse["result"];

export interface SqlBlockEditorDrawerProps {
   open: boolean;
   onClose: () => void;
   title: string;
   onExecute: () => void;
   isExecuting: boolean;
   isExecuteDisabled: boolean;
   executionRunId: string | null | undefined;
   code: string;
   onCodeChange: (code: string) => void;
   readonly: boolean;
   isDarkMode: boolean;
   dataId: string | undefined;
   table: ResultTable | undefined;
   isLoadingResults: boolean;
   loadError: Error | null | undefined;
}

export const SqlBlockEditorDrawer: React.FC<SqlBlockEditorDrawerProps> = ({
   open,
   onClose,
   title,
   onExecute,
   isExecuting,
   isExecuteDisabled,
   executionRunId,
   code,
   onCodeChange,
   readonly,
   isDarkMode,
   dataId,
   table,
   isLoadingResults,
   loadError
}) => {
   const { t } = useTranslation("notebook");
   const { token } = theme.useToken();

   return (
      <Drawer
         title={
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
               <DatabaseOutlined />
               <Text strong>{title}</Text>
            </div>
         }
         open={open}
         onClose={onClose}
         size="large"
         styles={{ body: { padding: 0 } }}
         destroyOnHidden
      >
         <div
            style={{
               height: "100%",
               display: "flex",
               flexDirection: "column"
            }}
         >
            {/* Header Row */}
            <div
               style={{
                  display: "flex",
                  alignItems: "center",
                  gap: token.marginSM,
                  padding: token.paddingSM,
                  borderBottom: `1px solid ${token.colorBorder}`,
                  backgroundColor: token.colorBgContainer,
                  flexWrap: "wrap",
                  justifyContent: "space-between"
               }}
            >
               <Button
                  type="primary"
                  onClick={onExecute}
                  disabled={isExecuteDisabled}
                  loading={isExecuting}
                  icon={<PlayCircleOutlined />}
               >
                  {t("sqlBlock.execute")}
               </Button>
               {/* Reachable while authoring; the block card header stays
                     free of it. */}
               <ExecutionRunLink executionRunId={executionRunId} />
            </div>

            {/* Main Workspace with Splitter */}
            <div style={{ flex: 1, minHeight: 0 }}>
               <Splitter orientation="vertical" style={{ height: "100%" }}>
                  <Splitter.Panel
                     defaultSize="50%"
                     min="300"
                     style={{
                        display: "flex",
                        flexDirection: "column"
                     }}
                  >
                     <div
                        style={{
                           height: "100%",
                           width: "100%",
                           display: "flex",
                           flexDirection: "column"
                           // paddingTop: token.paddingMD
                        }}
                     >
                        <Suspense
                           fallback={
                              <div
                                 style={{
                                    display: "flex",
                                    justifyContent: "center",
                                    alignItems: "center",
                                    height: "200px"
                                 }}
                              >
                                 <Text>{t("sqlBlock.loadingEditor")}</Text>
                              </div>
                           }
                        >
                           <div
                              style={{
                                 flex: 1,
                                 minHeight: 0,
                                 height: "100%"
                              }}
                           >
                              <LazySqlEditor
                                 value={code}
                                 onChange={onCodeChange}
                                 placeholder={
                                    readonly
                                       ? t("sqlBlock.noQuery")
                                       : t("sqlBlock.placeholder")
                                 }
                                 readOnly={readonly}
                                 isDarkMode={isDarkMode}
                                 borderRadius={0}
                                 borderless={true}
                                 fillParentHeight={true}
                              />
                           </div>
                        </Suspense>
                     </div>
                  </Splitter.Panel>

                  <Splitter.Panel
                     defaultSize="50%"
                     style={{ padding: token.padding }}
                  >
                     <Tabs
                        defaultActiveKey="output"
                        items={[
                           {
                              key: "output",
                              label: t("sqlBlock.output"),
                              children:
                                 !dataId && !table ? (
                                    <Text
                                       type="secondary"
                                       style={{ padding: token.paddingMD }}
                                    >
                                       {isExecuting
                                          ? t("sqlBlock.executingQuery")
                                          : t("sqlBlock.noOutput")}
                                    </Text>
                                 ) : isLoadingResults ? (
                                    <LoadingSpinner
                                       size="large"
                                       style={{
                                          minHeight: 200,
                                          padding: token.paddingMD
                                       }}
                                    />
                                 ) : loadError ? (
                                    <Alert
                                       type="error"
                                       showIcon
                                       banner
                                       title={t("sqlBlock.loadOutputFailed")}
                                       description={
                                          loadError.message ||
                                          t(
                                             "sqlBlock.loadOutputFailedDescription"
                                          )
                                       }
                                       style={{ margin: token.paddingMD }}
                                    />
                                 ) : table ? (
                                    <QueryResultsView
                                       response={{
                                          result: table,
                                          success: true,
                                          dataId: dataId
                                       }}
                                       loading={isExecuting}
                                    />
                                 ) : (
                                    <Alert
                                       type="info"
                                       showIcon
                                       banner
                                       title={t("sqlBlock.noDataAvailable")}
                                       description={t("sqlBlock.noRows")}
                                       style={{ margin: token.paddingMD }}
                                    />
                                 )
                           }
                        ]}
                        style={{
                           flex: 1,
                           display: "flex",
                           flexDirection: "column"
                        }}
                        tabBarStyle={{
                           paddingLeft: token.paddingMD,
                           paddingRight: token.paddingMD
                        }}
                     />
                  </Splitter.Panel>
               </Splitter>
            </div>
         </div>
      </Drawer>
   );
};
