import {
   CodeOutlined,
   FileTextOutlined,
   LineChartOutlined,
   RobotOutlined,
   TableOutlined
} from "@kontext-tech/icons";
import type { ArtifactOrigin, TriggerActorModel } from "@kontext-tech/schema";
import { Tag, Tooltip } from "antd";
import React from "react";

export interface GeneratedByTagProps {
   /** How the artifact was produced. Uploads render no tag. */
   origin?: ArtifactOrigin | null;
   /** Actor that produced the artifact, when known. */
   createdBy?: TriggerActorModel | null;
}

const ORIGIN_LABELS: Record<ArtifactOrigin, string> = {
   upload: "Uploaded",
   sql_query: "From SQL",
   agent_python: "Agent code",
   notebook_run: "Notebook run",
   chart_compose: "Composed chart"
};

const ORIGIN_ICONS: Record<ArtifactOrigin, React.ReactNode> = {
   upload: null,
   sql_query: <TableOutlined />,
   agent_python: <CodeOutlined />,
   notebook_run: <FileTextOutlined />,
   chart_compose: <LineChartOutlined />
};

const describeActor = (createdBy?: TriggerActorModel | null): string | null => {
   if (!createdBy) {
      return null;
   }
   switch (createdBy.type) {
      case "Agent":
         return "an AI agent";
      case "Notebook":
         return "a notebook";
      case "ChatSession":
         return "a chat session";
      case "Scheduler":
         return "a schedule";
      case "System":
         return null;
      default:
         return "you";
   }
};

/**
 * Compact provenance chip for file rows and metadata panels. It answers "where
 * did this come from?" without opening the file. Uploads render nothing, since
 * an uploaded file needs no generation hint.
 */
const GeneratedByTag: React.FC<GeneratedByTagProps> = ({
   origin,
   createdBy
}) => {
   if (!origin || origin === "upload") {
      return null;
   }

   const label = ORIGIN_LABELS[origin];
   const actor = describeActor(createdBy);
   const tooltip = actor
      ? `${label.replace(/^From /, "Generated from ")} by ${actor}`
      : label;

   return (
      <Tooltip title={tooltip}>
         <Tag
            icon={ORIGIN_ICONS[origin] ?? <RobotOutlined />}
            color="processing"
            style={{ marginInlineStart: 8 }}
         >
            {label}
         </Tag>
      </Tooltip>
   );
};

export default GeneratedByTag;
