import { PermissionButton } from "@kontext-tech/auth";
import { PERMISSION_CLAIMS } from "@kontext-tech/auth";
import { EyeOutlined, StopOutlined } from "@kontext-tech/icons";
import { JobRunStatus } from "@kontext-tech/schema";
import { Space } from "antd";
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
         <PermissionButton
            allowedPermissionClaims={[PERMISSION_CLAIMS.JOBS_READ]}
            type="text"
            icon={<EyeOutlined />}
            size="small"
            onClick={() => onViewDetails(jobRun.id || "")}
            tooltipWhenEnabled="View Details"
            useNativeTooltip={true}
         />
         {(jobRun.status === JobRunStatus.Queued ||
            jobRun.status === JobRunStatus.Dispatched ||
            jobRun.status === JobRunStatus.Running) && (
            <PermissionButton
               allowedPermissionClaims={[PERMISSION_CLAIMS.JOBS_UPDATE]}
               type="text"
               icon={<StopOutlined />}
               size="small"
               danger
               onClick={handleCancel}
               tooltipWhenEnabled="Cancel Job"
               useNativeTooltip={true}
            />
         )}
      </Space>
   );
};

export default JobRunActions;
