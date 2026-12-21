import { EyeOutlined, StopOutlined } from "@kontext-tech/icons";
import { JobRunStatus } from "@kontext-tech/schema";
import { Button, Space } from "antd";
import React from "react";
import type { JobRunActionsProps } from "../jobTypes";

const JobRunActions: React.FC<JobRunActionsProps> = ({
   jobRun,
   ui,
   onViewDetails,
   onCancel
}) => {
   const handleCancel = () => {
      if (onCancel) {
         onCancel(jobRun.id!, jobRun.job?.name || "Unknown Job");
      } else {
         ui.info("Job cancellation functionality coming soon");
      }
   };

   return (
      <Space size="small">
         <Button
            type="text"
            icon={<EyeOutlined />}
            size="small"
            title="View Details"
            onClick={() => onViewDetails(jobRun.id || "")}
         />
         {(jobRun.status === JobRunStatus.Queued ||
            jobRun.status === JobRunStatus.Dispatched ||
            jobRun.status === JobRunStatus.Running) && (
            <Button
               type="text"
               icon={<StopOutlined />}
               size="small"
               danger
               title="Cancel Job"
               onClick={handleCancel}
            />
         )}
      </Space>
   );
};

export default JobRunActions;
