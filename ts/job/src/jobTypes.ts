import type { UnifiedJobParameterModel } from "@kontext-tech/schema";

export type FetchJobParametersByTypeFn = (
   jobType: string
) => Promise<UnifiedJobParameterModel[]>;
