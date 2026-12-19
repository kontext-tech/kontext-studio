import type { ApiErrorResult } from "@kontext-tech/common";
import { ReloadOutlined } from "@kontext-tech/icons";
import { JobRunStatus } from "@kontext-tech/schema";
import type { TriggerActorModel } from "@kontext-tech/schema";
import type { UiFeedback } from "@kontext-tech/ui";
import type { TablePaginationConfig } from "antd";
import { Alert, Button, Select, Space } from "antd";
import React, { useState, type ReactNode } from "react";
import { useDataJobRuns } from "../useDataJobRuns";
import { useDataJobTypes } from "../useDataJobTypes";
import JobRunDetailsDrawer from "./JobRunDetailsDrawer";
import JobRunsTable from "./JobRunsTable";

const STATUS_OPTIONS: { label: string; value: JobRunStatus }[] = [
   { label: "Queued", value: JobRunStatus.Queued },
   { label: "Dispatched", value: JobRunStatus.Dispatched },
   { label: "Running", value: JobRunStatus.Running },
   { label: "Succeeded", value: JobRunStatus.Succeeded },
   { label: "Failed", value: JobRunStatus.Failed },
   { label: "Canceled", value: JobRunStatus.Canceled },
   { label: "Timed Out", value: JobRunStatus.TimedOut },
   { label: "Dead Lettered", value: JobRunStatus.DeadLettered }
];

export interface JobRunsPanelProps {
   projectId: string;
   selectedRunId?: string | null;
   onSelectedRunIdChange?: (runId: string | null) => void;
   errorHandler?: (error: ApiErrorResult) => Promise<void>;
   ui: UiFeedback;
   renderTriggerActor?: (actor: TriggerActorModel) => ReactNode;
}

export const JobRunsPanel: React.FC<JobRunsPanelProps> = ({
   projectId,
   selectedRunId: controlledSelectedRunId,
   onSelectedRunIdChange,
   errorHandler,
   ui,
   renderTriggerActor
}) => {
   const isSelectedRunIdControlled = controlledSelectedRunId !== undefined;
   const { fetchJobParametersByType, jobTypes } = useDataJobTypes(
      projectId,
      errorHandler
   );
   const {
      jobRuns,
      totalCount,
      loading,
      error,
      pageIndex,
      pageSize,
      status,
      setPageIndex,
      setPageSize,
      setStatus,
      loadJobRuns,
      getJobRun,
      getJobRunLogs,
      resetJobRuns,
      cancelJobRun
   } = useDataJobRuns(projectId, errorHandler);

   const [uncontrolledSelectedRunId, setUncontrolledSelectedRunId] = useState<
      string | null
   >(null);
   const selectedRunId = isSelectedRunIdControlled
      ? controlledSelectedRunId
      : uncontrolledSelectedRunId;

   const pagination = {
      current: pageIndex,
      pageSize,
      total: totalCount
   };

   const handleTableChange = (newPagination: TablePaginationConfig) => {
      setPageIndex(newPagination.current || 1);
      setPageSize(newPagination.pageSize || 10);
   };

   const handleStatusChange = (value: JobRunStatus | undefined) => {
      setStatus(value);
      setPageIndex(1);
   };

   const clearFilters = () => {
      setStatus(undefined);
      setPageIndex(1);
   };

   const updateSelectedRunId = (runId: string | null) => {
      if (!isSelectedRunIdControlled) {
         setUncontrolledSelectedRunId(runId);
      }

      onSelectedRunIdChange?.(runId);
   };

   const viewJobRunDetails = (runId: string) => {
      updateSelectedRunId(runId);
   };

   const closeJobRunDetails = () => {
      updateSelectedRunId(null);
   };

   const handleCancel = async (runId: string, jobName: string) => {
      const confirmed = await new Promise<boolean>((resolve) => {
         ui.confirm({
            title: "Cancel run",
            content: `Cancel "${jobName}"? In-flight work is stopped.`,
            okText: "Cancel run",
            okButtonProps: { danger: true },
            cancelText: "Keep running",
            onOk: () => resolve(true),
            onCancel: () => resolve(false)
         });
      });

      if (!confirmed) {
         return;
      }

      const success = await cancelJobRun(runId);
      if (success) {
         ui.success("Run cancelled");
      } else {
         ui.error("Failed to cancel run");
      }
   };

   return (
      <Space orientation="vertical" size="large" style={{ width: "100%" }}>
         <Space wrap>
            <Select
               placeholder="Filter by status"
               allowClear
               style={{ width: 150 }}
               value={status}
               onChange={handleStatusChange}
               options={STATUS_OPTIONS}
            />
            <Button onClick={clearFilters}>Clear Filters</Button>
            <Button
               icon={<ReloadOutlined />}
               loading={loading}
               onClick={() => void loadJobRuns()}
            >
               Refresh
            </Button>
         </Space>

         {error && (
            <Alert
               title="Error Loading Job Runs"
               description={error}
               type="error"
               closable
               style={{ marginBottom: "16px" }}
            />
         )}

         <JobRunsTable
            jobRuns={jobRuns}
            jobTypes={jobTypes}
            loading={loading}
            pagination={pagination}
            onTableChange={handleTableChange}
            jobRunActions={{
               onViewDetails: viewJobRunDetails,
               onCancel: handleCancel,
               ui
            }}
            renderTriggerActor={renderTriggerActor}
         />

         <JobRunDetailsDrawer
            open={!!selectedRunId}
            selectedRunId={selectedRunId}
            fetchJobParametersByType={fetchJobParametersByType}
            getJobRun={getJobRun}
            getJobRunLogs={getJobRunLogs}
            resetJobRuns={resetJobRuns}
            cancelJobRun={cancelJobRun}
            ui={ui}
            onClose={closeJobRunDetails}
            onJobRunReset={() => void loadJobRuns()}
            renderTriggerActor={renderTriggerActor}
         />
      </Space>
   );
};
