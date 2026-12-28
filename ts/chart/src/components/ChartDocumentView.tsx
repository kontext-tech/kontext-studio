import { extractChartDataRows } from "@kontext-tech/common";
import { formatDateTime, useTranslation } from "@kontext-tech/i18n";
import { SaveOutlined } from "@kontext-tech/icons";
import { QueryRerunButton } from "@kontext-tech/query";
import QueryResultsView from "@kontext-tech/query/query-results";
import type {
   ChartDocument,
   DataTable,
   QueryResponse
} from "@kontext-tech/schema";
import { useTheme } from "@kontext-tech/theme";
import { LoadingSpinner, ProvenanceInfo } from "@kontext-tech/ui";
import { Alert, Button, Empty, Modal, Tabs, Tag } from "antd";
import { useMemo, useState } from "react";
import type { ChartConfig, ChartType } from "../types/chart";
import { resolveChartQueryResponse } from "../utils/chartQueryResponse";
import { ChartBuilder } from "./ChartBuilder";
import { ChartFactory } from "./ChartFactory";

export interface ChartDocumentViewProps {
   chart: ChartDocument;
   remoteTable?: DataTable;
   isRemoteDataLoading?: boolean;
   remoteDataError?: Error | null;
   readonly?: boolean;
   canEdit?: boolean;
   onSave?: (updatedChart: ChartDocument) => Promise<boolean>;
   isSaving?: boolean;
   /** Project ID, needed to re-run the chart's saved query. */
   projectId?: string;
   /** Called after a successful in-place refresh of the chart's backing data. */
   onDataRefreshed?: (response: QueryResponse) => void | Promise<void>;
}

const ChartDocumentView: React.FC<ChartDocumentViewProps> = ({
   chart,
   remoteTable,
   isRemoteDataLoading = false,
   remoteDataError = null,
   readonly = false,
   canEdit = false,
   onSave,
   isSaving = false,
   projectId,
   onDataRefreshed
}) => {
   const { isDarkMode } = useTheme();
   const { t } = useTranslation("chart");
   const [isEditing, setIsEditing] = useState(false);
   const [tempConfig, setTempConfig] = useState<ChartConfig | null>(null);

   const chartData = useMemo(
      () => extractChartDataRows(chart || undefined, remoteTable),
      [chart, remoteTable]
   );

   const isEmbedded = !!chart?.inlineData;
   const dataId = chart?.dataRef?.dataId;
   const isChartDataLoading = isEmbedded ? false : isRemoteDataLoading;
   const chartDataError = isEmbedded ? undefined : remoteDataError;
   const isLoading = isChartDataLoading || isRemoteDataLoading;
   const error = chartDataError || remoteDataError;

   const handleDataRefreshed = async (response: QueryResponse) => {
      try {
         await onDataRefreshed?.(response);
      } finally {
         if (dataId && canEdit && onSave && chart.metadata && response.result) {
            const rowCount =
               response.result.rowCount ?? response.result.rows?.length ?? 0;
            await onSave({
               ...chart,
               dataSummary: {
                  columns: response.result.columns ?? [],
                  rowCount,
                  dataId
               },
               metadata: {
                  ...chart.metadata,
                  modifiedAt: new Date().toISOString()
               }
            });
         }
      }
   };

   const refreshDisabledReason = isEmbedded
      ? t("document.refreshDisabledEmbedded")
      : !dataId
        ? t("document.refreshDisabledNoData")
        : undefined;

   const queryResponse = useMemo<QueryResponse | null>(() => {
      return resolveChartQueryResponse(chart, remoteTable);
   }, [chart, remoteTable]);

   const handleEdit = () => {
      setTempConfig({ ...chart.config });
      setIsEditing(true);
   };

   const handleConfigChange = (data: {
      chartType: ChartType;
      chartConfig: ChartConfig;
   }) => {
      setTempConfig(data.chartConfig);
   };

   const handleSave = async () => {
      if (!tempConfig || !onSave) return;

      const updatedChart: ChartDocument = {
         ...chart,
         config: tempConfig
      };

      const success = await onSave(updatedChart);
      if (success) {
         setIsEditing(false);
      }
   };

   if (isLoading && !error) {
      return <LoadingSpinner size="large" style={{ height: "400px" }} />;
   }

   if (error) {
      return (
         <Alert
            title={t("document.errorLoadingData")}
            description={error.message}
            type="error"
            showIcon
            style={{ margin: "16px" }}
         />
      );
   }

   return (
      <div
         style={{
            height: "100%",
            display: "flex",
            flexDirection: "column",
            overflow: "hidden"
         }}
      >
         <div
            style={{
               flex: 1,
               overflow: "hidden",
               display: "flex",
               flexDirection: "column"
            }}
         >
            <Tabs
               defaultActiveKey="chart"
               tabBarStyle={{
                  marginLeft: 16,
                  marginRight: 16,
                  marginBottom: 0
               }}
               tabBarExtraContent={
                  <QueryRerunButton
                     projectId={projectId}
                     sql={chart.dataRef?.code}
                     sessionId={chart.metadata?.querySessionId}
                     baselineRowCount={chart.dataSummary?.rowCount}
                     title={chart.name}
                     refresh={
                        !isEmbedded && dataId
                           ? {
                                existingDataId: dataId,
                                chatSessionId: chart.metadata?.chatSessionId,
                                onRefreshed: handleDataRefreshed
                             }
                           : undefined
                     }
                     refreshDisabledReason={refreshDisabledReason}
                  />
               }
               style={{ height: "100%" }}
               items={[
                  {
                     key: "chart",
                     label: <span>{t("document.chartTab")}</span>,
                     children: (
                        <div
                           style={{
                              padding: "16px",
                              height: "100%",
                              overflow: "auto"
                           }}
                        >
                           <ChartFactory
                              config={{
                                 ...chart.config,
                                 data: chartData,
                                 title: chart.config.title || chart.name
                              }}
                              isDarkMode={isDarkMode}
                              extra={
                                 !readonly &&
                                 canEdit &&
                                 onSave && (
                                    <Button
                                       type="text"
                                       onClick={handleEdit}
                                       size="small"
                                    >
                                       {t("document.edit")}
                                    </Button>
                                 )
                              }
                           />
                        </div>
                     )
                  },
                  {
                     key: "data",
                     label: <span>{t("document.dataTab")}</span>,
                     children: (
                        <div
                           style={{
                              padding: "16px",
                              height: "100%",
                              overflow: "hidden"
                           }}
                        >
                           {queryResponse ? (
                              <QueryResultsView response={queryResponse} />
                           ) : (
                              <Empty
                                 description={t("document.noUnderlyingData")}
                              />
                           )}
                        </div>
                     )
                  },
                  {
                     key: "metadata",
                     label: <span>{t("document.metadataTab")}</span>,
                     children: (
                        <div
                           style={{
                              padding: "16px",
                              height: "100%",
                              overflow: "auto"
                           }}
                        >
                           <ProvenanceInfo
                              notebookId={chart.metadata?.notebookId}
                              querySessionId={chart.metadata?.querySessionId}
                              chatSessionId={chart.metadata?.chatSessionId}
                              sql={chart.dataRef?.code}
                              createdAt={chart.metadata?.createdAt}
                              extraItems={[
                                 ...(chart.metadata?.author
                                    ? [
                                         {
                                            key: "author",
                                            label: t("document.author"),
                                            children: chart.metadata.author
                                         }
                                      ]
                                    : []),
                                 ...(chart.metadata?.modifiedAt
                                    ? [
                                         {
                                            key: "modifiedAt",
                                            label: t("document.modified"),
                                            children: formatDateTime(
                                               chart.metadata.modifiedAt
                                            )
                                         }
                                      ]
                                    : []),
                                 ...(chart.metadata?.version
                                    ? [
                                         {
                                            key: "version",
                                            label: t("document.version"),
                                            children: chart.metadata.version
                                         }
                                      ]
                                    : [])
                              ]}
                           />
                           {chart.metadata?.description && (
                              <p style={{ marginTop: 16 }}>
                                 {chart.metadata.description}
                              </p>
                           )}
                           {chart.metadata?.tags?.length ? (
                              <div style={{ marginTop: 8 }}>
                                 {chart.metadata.tags.map((tag) => (
                                    <Tag key={tag}>{tag}</Tag>
                                 ))}
                              </div>
                           ) : null}
                        </div>
                     )
                  }
               ]}
            />
         </div>

         <Modal
            title={t("document.editConfigTitle")}
            open={isEditing}
            onCancel={() => !isSaving && setIsEditing(false)}
            onOk={handleSave}
            confirmLoading={isSaving}
            width={1000}
            destroyOnHidden
            okText={t("document.saveToFile")}
            okButtonProps={{ icon: <SaveOutlined /> }}
         >
            <div style={{ minHeight: 400, paddingTop: 16 }}>
               {tempConfig && (
                  <ChartBuilder
                     data={{
                        chartType: tempConfig.chartType,
                        chartConfig: tempConfig
                     }}
                     chartData={chartData}
                     isDarkMode={isDarkMode}
                     onChange={handleConfigChange}
                  />
               )}
            </div>
         </Modal>
      </div>
   );
};

export default ChartDocumentView;
