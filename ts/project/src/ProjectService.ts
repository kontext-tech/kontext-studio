import type { ApiAuthContext, ApiErrorResult } from "@kontext-tech/common";
import { ApiResult, HttpApiService } from "@kontext-tech/common";
import { HostClient } from "@kontext-tech/host-api";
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

   async getUserProjects(
      userId: string,
      filter?: string
   ): Promise<ApiResult<ProjectModel[]>> {
      void userId;
      return this.wrap(async () => {
         const result = await this.createHostClient().getProjects({ filter });
         return result.items || [];
      });
   }

   async getProject(projectId: string): Promise<ApiResult<ProjectModel>> {
      return this.wrap(async () => {
         const result = await this.requestJson<ProjectModel>(
            `/project/${encodeURIComponent(projectId)}`
         );
         return result;
      });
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
      pageSize: number = 10,
      roleFilters?: string[],
      includePublic: boolean = true,
      includePrivate: boolean = true,
      includeDeleted: boolean = false
   ): Promise<ApiResult<PaginatedListOfProjectModel>> {
      return this.wrap(async () => {
         const result = await this.createHostClient().getProjects({
            filter,
            roleFilters,
            includePublic,
            includePrivate,
            includeDeleted,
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

   async deleteProject(projectId: string): Promise<ApiResult<void>> {
      return this.wrap(async () => {
         await this.requestJson<void>(
            `/project/${encodeURIComponent(projectId)}`,
            {
               method: "DELETE"
            }
         );
         return undefined;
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

   private createHostClient(): HostClient {
      const config = this.getApiClientConfiguration();
      return new HostClient({
         basePath: config.basePath,
         accessToken: this.currentAuthContext.accessToken,
         credentials: config.credentials as RequestCredentials,
         headers: config.headers
      });
   }
}
