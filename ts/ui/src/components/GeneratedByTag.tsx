import {
   CodeOutlined,
   FileTextOutlined,
   LineChartOutlined,
   RobotOutlined,
   TableOutlined
} from "@kontext-tech/icons";
import { useTranslation } from "@kontext-tech/i18n";
import type { ArtifactOrigin, TriggerActorModel } from "@kontext-tech/schema";
import { Tag, Tooltip } from "antd";
import React from "react";

export interface GeneratedByTagProps {
   /** How the artifact was produced. Uploads render no tag. */
   origin?: ArtifactOrigin | null;
   /** Actor that produced the artifact, when known. */
   createdBy?: TriggerActorModel | null;
}

const ORIGIN_LABEL_KEYS: Record<ArtifactOrigin, string> = {
   upload: "generatedBy.uploaded",
   sql_query: "generatedBy.fromSql",
   agent_python: "generatedBy.agentCode",
   notebook_run: "generatedBy.notebookRun",
   chart_compose: "generatedBy.composedChart"
};

const ORIGIN_TOOLTIP_KEYS: Record<ArtifactOrigin, string> = {
   upload: "generatedBy.uploaded",
   sql_query: "generatedBy.tooltip.sqlQuery",
   agent_python: "generatedBy.tooltip.agentPython",
   notebook_run: "generatedBy.tooltip.notebookRun",
   chart_compose: "generatedBy.tooltip.chartCompose"
};

const ORIGIN_ICONS: Record<ArtifactOrigin, React.ReactNode> = {
   upload: null,
   sql_query: <TableOutlined />,
   agent_python: <CodeOutlined />,
   notebook_run: <FileTextOutlined />,
   chart_compose: <LineChartOutlined />
};

const actorKey = (createdBy?: TriggerActorModel | null): string | null => {
   if (!createdBy) {
      return null;
   }
   switch (createdBy.type) {
      case "Agent":
         return "generatedBy.actor.aiAgent";
      case "Notebook":
         return "generatedBy.actor.notebook";
      case "ChatSession":
         return "generatedBy.actor.chatSession";
      case "Scheduler":
         return "generatedBy.actor.schedule";
      case "System":
         return null;
      default:
         return "generatedBy.actor.you";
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
   const { t } = useTranslation("common");

   if (!origin || origin === "upload") {
      return null;
   }

   const label = t(ORIGIN_LABEL_KEYS[origin]);
   const actorKeyName = actorKey(createdBy);
   const tooltip = actorKeyName
      ? t(ORIGIN_TOOLTIP_KEYS[origin], {
           actor: t(actorKeyName)
        })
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
