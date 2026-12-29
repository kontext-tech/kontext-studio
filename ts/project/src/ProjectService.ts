import type { ApiAuthContext, ApiErrorResult } from "@kontext-tech/common";
import { ApiResult, HttpApiService } from "@kontext-tech/common";
import type {
   CreateProjectRequest,
   FoundationModel,
   PaginatedListOfProjectModel,
   ProjectModel,
   UpdateProjectRequest
} from "@kontext-tech/schema";

export class ProjectService extends HttpApiService {
   constructor(
      authContext: ApiAuthContext,
      errorHandler?: (error: ApiErrorResult) => Promise<void>,
      customBasePath?: string
   ) {
      super(authContext, errorHandler, customBasePath);
   }

   async createProject(
      project: CreateProjectRequest
   ): Promise<ApiResult<ProjectModel>> {
      return this.wrap(async () => {
         const result = await this.requestJson<ProjectModel>("/project", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(project)
         });
         return result;
      });
   }

   async updateProject(
      projectId: string,
      project: UpdateProjectRequest
   ): Promise<ApiResult<void>> {
      return this.wrap(async () => {
         await this.requestJson<ProjectModel>(
            `/project/${encodeURIComponent(projectId)}`,
            {
               method: "PUT",
               headers: { "Content-Type": "application/json" },
               body: JSON.stringify(project)
            }
         );
         return undefined;
      });
   }

   async getFilteredProjects(
      filter?: string,
      pageIndex: number = 1,
      pageSize: number = 10
   ): Promise<ApiResult<PaginatedListOfProjectModel>> {
      return this.wrap(async () => {
         const result = await this.createHostClient().getProjects({
            filter,
            pageIndex,
            pageSize
         });
         return result;
      });
   }

   async getProjectByCode(
      projectCode: string
   ): Promise<ApiResult<ProjectModel>> {
      return this.wrap(async () => {
         const result =
            await this.createHostClient().getProjectByCode(projectCode);
         return result;
      });
   }

   async getFoundationModels(): Promise<ApiResult<FoundationModel[]>> {
      return this.wrap(async () => {
         const result = await this.requestJson<FoundationModel[]>(
            this.buildPath("/project/foundation-models")
         );
         return result;
      });
   }
}
