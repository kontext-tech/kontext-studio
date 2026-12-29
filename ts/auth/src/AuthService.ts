import type { ApiAuthContext, ApiErrorResult } from "@kontext-tech/common";
import { ApiResult, HttpApiService } from "@kontext-tech/common";
import type { HostAuthBootstrap } from "@kontext-tech/common";
import { translate } from "@kontext-tech/i18n";
import type { AccessTokenResponse } from "@kontext-tech/schema";

export class AuthService extends HttpApiService {
   constructor(
      authContext: ApiAuthContext,
      errorHandler?: (error: ApiErrorResult) => Promise<void>,
      customBasePath?: string
   ) {
      super(authContext, errorHandler, customBasePath);
   }

   async bootstrap(): Promise<ApiResult<AccessTokenResponse | null>> {
      try {
         const bootstrap = await this.createHostClient().bootstrap();
         if (!bootstrap.accessToken) {
            return ApiResult.success(null);
         }
         return ApiResult.success(bootstrap.accessToken);
      } catch (error) {
         // The bootstrap probe is an auth-status check: a 401 is the expected
         // outcome before first-run setup or sign-in, and must not fire the
         // global error toast. Callers handle the failure signal themselves.
         return ApiResult.failure(await this.parseApiError(error));
      }
   }

   async getHostBootstrap(): Promise<ApiResult<HostAuthBootstrap>> {
      return this.wrap(async () => {
         return await this.createHostClient().bootstrap();
      });
   }

   async refreshToken(
      errorHandler?: (errorResult: ApiErrorResult) => Promise<void>
   ): Promise<ApiResult<AccessTokenResponse>> {
      try {
         const bootstrap = await this.createHostClient().refresh();
         if (!bootstrap.accessToken) {
            return ApiResult.failure({
               title: translate("auth", "service.refreshFailedTitle"),
               status: 401,
               messages: [translate("auth", "service.refreshFailedMessage")],
               isAuthError: true
            });
         }
         return ApiResult.success(bootstrap.accessToken);
      } catch (error) {
         const errorResult = await this.parseApiError(error);
         if (errorHandler) {
            await errorHandler(errorResult);
         } else {
            await this.errorHandler?.(errorResult);
         }
         return ApiResult.failure(errorResult);
      }
   }

   async logout(): Promise<ApiResult<boolean>> {
      return this.wrap(async () => {
         await this.createHostClient().logout();
         return true;
      });
   }
}
