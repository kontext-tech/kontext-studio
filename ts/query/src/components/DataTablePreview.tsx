import type { InlineData, QueryResponse } from "@kontext-tech/schema";
import { GeneratedByTag, ProvenanceInfo } from "@kontext-tech/ui";
import { Empty, Flex, Tabs } from "antd";
import React from "react";
import QueryRerunButton from "./QueryRerunButton";
import QueryResultsTable from "./QueryResultsTable";

export interface DataTablePreviewProps {
   data: InlineData;
   compact?: boolean;
   /** Project ID, needed to re-run the saved query from the metadata tab. */
   projectId?: string;
   /** Backing `.dt` file ID; when set, the preview can refresh it in place. */
   fileId?: string;
   /** Called after a successful in-place refresh so hosts can refresh caches. */
   onRefreshed?: (response: QueryResponse) => void | Promise<void>;
}

/**
 * DataTablePreview - Shared component to display a data table from InlineData
 *
 * When the data table carries generation provenance, a Metadata tab is shown
 * alongside the table so users can trace it back to the notebook, query
 * session, or AI chat session that produced it.
 */
const DataTablePreview: React.FC<DataTablePreviewProps> = ({
   data,
   compact = false,
   projectId,
   fileId,
   onRefreshed
}) => {
   const table = data.table;
   const metadata = data.metadata;
   const hasMetadata =
      !!metadata &&
      Object.values(metadata).some(
         (value) => value !== null && value !== undefined && value !== ""
      );

   const generatedBy = metadata?.createdByType
      ? { type: metadata.createdByType, id: metadata.createdById ?? null }
      : null;

   const rerunAction = (
      <QueryRerunButton
         projectId={projectId}
         sql={metadata?.sql}
         sessionId={metadata?.querySessionId}
         baselineRowCount={metadata?.rowCount ?? table?.rowCount}
         title={data.title}
         refresh={
            fileId
               ? {
                    existingDataId: fileId,
                    chatSessionId: metadata?.chatSessionId ?? undefined,
                    onRefreshed
                 }
               : undefined
         }
      />
   );

   const tableNode = table ? (
      <QueryResultsTable result={table} compact={compact} />
   ) : (
      <Empty description="No table data available" />
   );

   if (!hasMetadata) {
      return (
         <div
            className="kontext-data-table-preview"
            style={{ padding: compact ? "12px" : "16px", height: "100%" }}
         >
            {tableNode}
         </div>
      );
   }

   return (
      <div
         className="kontext-data-table-preview"
         style={{ padding: compact ? "12px" : "16px", height: "100%" }}
      >
         <Tabs
            defaultActiveKey="data"
            size="small"
            tabBarExtraContent={
               <Flex align="center" gap={4}>
                  <GeneratedByTag
                     origin={metadata?.origin}
                     createdBy={generatedBy}
                  />
                  {rerunAction}
               </Flex>
            }
            items={[
               {
                  key: "data",
                  label: "Data",
                  children: tableNode
               },
               {
                  key: "metadata",
                  label: "Metadata",
                  children: (
                     <ProvenanceInfo
                        notebookId={metadata?.notebookId}
                        querySessionId={metadata?.querySessionId}
                        chatSessionId={metadata?.chatSessionId}
                        sql={metadata?.sql}
                        createdAt={metadata?.createdAt}
                        rowCount={metadata?.rowCount}
                     />
                  )
               }
            ]}
         />
      </div>
   );
};

export default DataTablePreview;
