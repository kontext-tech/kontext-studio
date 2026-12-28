import type { ApiAuthContext, ApiErrorResult } from "@kontext-tech/common";
import { ApiResult, HttpApiService } from "@kontext-tech/common";
import type {
   CodeExecutionSettings,
   FileAccessSettings,
   InstallPythonPackagesRequest,
   PythonEnvironmentInfo,
   UpdateCodeExecutionSettingsRequest,
   UpdateFileAccessSettingsRequest
} from "@kontext-tech/schema";

export class AccountService extends HttpApiService {
   constructor(
      authContext: ApiAuthContext,
      errorHandler?: (error: ApiErrorResult) => Promise<void>,
      customBasePath?: string
   ) {
      super(authContext, errorHandler, customBasePath);
   }

   async getPythonEnvironment(): Promise<ApiResult<PythonEnvironmentInfo>> {
      return this.wrap(async () => {
         const response = await this.requestJson<PythonEnvironmentInfo>(
            "/host/account/python-environment"
         );
         return response;
      });
   }

   async preparePythonEnvironment(): Promise<ApiResult<PythonEnvironmentInfo>> {
      return this.wrap(async () => {
         const response = await this.requestJson<PythonEnvironmentInfo>(
            "/host/account/python-environment/prepare",
            {
               method: "POST"
            }
         );
         return response;
      });
   }

   async installPythonPackages(
      request: InstallPythonPackagesRequest
   ): Promise<ApiResult<PythonEnvironmentInfo>> {
      return this.wrap(async () => {
         const response = await this.requestJson<PythonEnvironmentInfo>(
            "/host/account/python-environment/install",
            {
               method: "POST",
               headers: { "Content-Type": "application/json" },
               body: JSON.stringify(request)
            }
         );
         return response;
      });
   }

   async getCodeExecutionSettings(): Promise<ApiResult<CodeExecutionSettings>> {
      return this.wrapInline(async () => {
         return await this.requestJson<CodeExecutionSettings>(
            "/host/settings/code-execution"
         );
      });
   }

   async updateCodeExecutionSettings(
      request: UpdateCodeExecutionSettingsRequest
   ): Promise<ApiResult<CodeExecutionSettings>> {
      return this.wrapInline(async () => {
         return await this.requestJson<CodeExecutionSettings>(
            "/host/settings/code-execution",
            {
               method: "PUT",
               headers: { "Content-Type": "application/json" },
               body: JSON.stringify(request)
            }
         );
      });
   }

   async getFileAccessSettings(): Promise<ApiResult<FileAccessSettings>> {
      return this.wrapInline(async () => {
         return await this.requestJson<FileAccessSettings>(
            "/host/settings/file-access"
         );
      });
   }

   async updateFileAccessSettings(
      request: UpdateFileAccessSettingsRequest
   ): Promise<ApiResult<FileAccessSettings>> {
      return this.wrapInline(async () => {
         return await this.requestJson<FileAccessSettings>(
            "/host/settings/file-access",
            {
               method: "PUT",
               headers: { "Content-Type": "application/json" },
               body: JSON.stringify(request)
            }
         );
      });
   }
}
