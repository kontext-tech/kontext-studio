import { translate } from "@kontext-tech/i18n";
import { JobRunStatus, JobTriggerType } from "@kontext-tech/schema";
import type { TriggerActorModel } from "@kontext-tech/schema";
import dayjs from "dayjs";

const JOB_RUN_STATUS_KEYS: Record<
   JobRunStatus,
   { key: string; color: string }
> = {
   [JobRunStatus.Queued]: { key: "status.queued", color: "blue" },
   [JobRunStatus.Dispatched]: { key: "status.dispatched", color: "geekblue" },
   [JobRunStatus.Running]: { key: "status.running", color: "processing" },
   [JobRunStatus.Succeeded]: { key: "status.succeeded", color: "success" },
   [JobRunStatus.Failed]: { key: "status.failed", color: "error" },
   [JobRunStatus.Canceled]: { key: "status.canceled", color: "warning" },
   [JobRunStatus.TimedOut]: { key: "status.timedOut", color: "error" },
   [JobRunStatus.DeadLettered]: { key: "status.deadLettered", color: "error" }
};

export const getJobRunStatusInfo = (status?: JobRunStatus) => {
   if (status === undefined || !JOB_RUN_STATUS_KEYS[status]) {
      return { name: translate("job", "status.unknown"), color: "default" };
   }
   const info = JOB_RUN_STATUS_KEYS[status];
   return { name: translate("job", info.key), color: info.color };
};

const JOB_TRIGGER_TYPE_KEYS: Record<JobTriggerType, string> = {
   [JobTriggerType.Manual]: "triggerTypes.manual",
   [JobTriggerType.Scheduled]: "triggerTypes.scheduled",
   [JobTriggerType.Event]: "triggerTypes.event",
   [JobTriggerType.Retry]: "triggerTypes.retry",
   [JobTriggerType.Dependency]: "triggerTypes.dependency",
   [JobTriggerType.Interactive]: "triggerTypes.interactive"
};

export const getJobTriggerTypeName = (triggerType?: JobTriggerType) => {
   if (triggerType === undefined || !JOB_TRIGGER_TYPE_KEYS[triggerType]) {
      return translate("job", "triggerTypes.unknown");
   }
   return translate("job", JOB_TRIGGER_TYPE_KEYS[triggerType]);
};

export const getJobRunDuration = (
   startTime?: Date | null,
   endTime?: Date | null
): string => {
   if (!startTime) return "-";
   const start = dayjs(startTime);
   const end = endTime ? dayjs(endTime) : dayjs();
   const durationMs = end.diff(start, "millisecond");
   const durationSec = Math.floor(durationMs / 1000);

   if (durationSec < 60) {
      const ms = durationMs % 1000;
      return ms > 0
         ? `${durationSec}.${ms.toString().padStart(3, "0")}s`
         : `${durationSec}s`;
   }
   if (durationSec < 3600) {
      return `${Math.floor(durationSec / 60)}m ${durationSec % 60}s`;
   }
   return `${Math.floor(durationSec / 3600)}h ${Math.floor((durationSec % 3600) / 60)}m`;
};

/**
 * Human-readable label for a structured trigger actor.
 *
 * The label is intentionally generic; callers that can resolve a route should
 * render a link instead and use this only as the fallback text.
 */
export const getTriggerActorLabel = (
   actor?: TriggerActorModel | null
): string | undefined => {
   if (!actor) {
      return undefined;
   }

   const shortId = actor.id ? actor.id.slice(0, 8) : undefined;

   switch (actor.type) {
      case "User":
         return shortId
            ? translate("job", "actors.userWithId", { id: shortId })
            : translate("job", "actors.user");
      case "Notebook":
         return translate("job", "actors.notebook");
      case "ChatSession":
         return translate("job", "actors.chatSession");
      case "File":
         return translate("job", "actors.file");
      case "Agent":
         return actor.id ?? translate("job", "actors.agent");
      case "Scheduler":
         return shortId
            ? translate("job", "actors.schedulerWithId", { id: shortId })
            : translate("job", "actors.scheduler");
      case "Event":
         return shortId
            ? translate("job", "actors.eventWithId", { id: shortId })
            : translate("job", "actors.event");
      case "System":
         return actor.id ?? translate("job", "actors.system");
      default:
         return actor.type;
   }
};
