import type { ApiAuthContext, ApiErrorResult } from "@kontext-tech/common";
import { ApiResult, DataApiBaseService } from "@kontext-tech/common";
import type { UnifiedJobTypeModel } from "@kontext-tech/schema";

/**
 * Service for managing project-scoped jobs via the Data API.
 * This service handles Python jobs stored in project-scoped SQLite databases.
 */
export class DataJobService extends DataApiBaseService {
   constructor(
      authContext: ApiAuthContext,
      errorHandler?: (error: ApiErrorResult) => Promise<void>
   ) {
      super(authContext, errorHandler);
   }

   async getJobTypes(
      projectId: string
   ): Promise<ApiResult<UnifiedJobTypeModel[]>> {
      return this.wrap(async () => {
         const result = await this.request(
            this.apiClient.GET("/jobs/types", {
               params: { query: { projectId } }
            })
         );
         return result;
      });
   }

   async getJobType(
      projectId: string,
      jobType: string
   ): Promise<ApiResult<UnifiedJobTypeModel>> {
      return this.wrap(async () => {
         const result = await this.request(
            this.apiClient.GET("/jobs/types/{jobType}", {
               params: {
                  path: { jobType },
                  query: { projectId }
               }
            })
         );
         return result;
      });
   }
}
