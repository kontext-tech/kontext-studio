import type { ApiAuthContext, ApiErrorResult } from "@kontext-tech/common";
import { ApiResult, HttpApiService } from "@kontext-tech/common";
import type { ModelSelection } from "@kontext-tech/schema";

export class ModelSelectionService extends HttpApiService {
   constructor(
      authContext: ApiAuthContext,
      errorHandler?: (error: ApiErrorResult) => Promise<void>,
      customBasePath?: string
   ) {
      super(authContext, errorHandler, customBasePath);
   }

   async getModelSelections(): Promise<ApiResult<ModelSelection[]>> {
      return this.wrap(async () => {
         const result =
            await this.requestJson<ModelSelection[]>("/model-selections");
         return result;
      });
   }
}
