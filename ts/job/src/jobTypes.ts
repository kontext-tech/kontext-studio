import type {
   JobRunModel,
   UnifiedJobParameterModel
} from "@kontext-tech/schema";
import type { UiFeedback } from "@kontext-tech/ui";

export type FetchJobParametersByTypeFn = (
   jobType: string
) => Promise<UnifiedJobParameterModel[]>;

export interface JobRunActionsProps {
   jobRun: JobRunModel;
   ui: UiFeedback;
   onViewDetails: (runId: string) => void;
   onCancel?: (runId: string, jobName: string) => void;
}
