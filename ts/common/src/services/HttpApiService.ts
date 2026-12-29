import { getLocale } from "@kontext-tech/i18n";
import { ApiRequestError, parseResponseToApiError } from "../utils/apiError";
import { ApiBaseService } from "./ApiBaseService";

/**
 * Base class for services that call REST paths not yet covered by the
 * openapi-fetch contract. Shares auth, base URL, error normalization, and
 * wrapping with {@link ApiBaseService}.
 */
export abstract class HttpApiService extends ApiBaseService {
   protected async requestJson<T>(
      path: string,
      init: RequestInit = {}
   ): Promise<T> {
      const config = this.getApiClientConfiguration();
      const headers = new Headers(init.headers);
      const hasExplicitAcceptLanguage = headers.has("Accept-Language");
      const configHeaders = (config.headers ?? {}) as Record<string, string>;

      for (const [key, value] of Object.entries(configHeaders)) {
         if (
            key.toLowerCase() === "accept-language" &&
            hasExplicitAcceptLanguage
         ) {
            continue;
         }
         headers.set(key, value);
      }
      if (!headers.has("Accept-Language")) {
         headers.set("Accept-Language", getLocale());
      }

      const response = await fetch(`${config.baseUrl || ""}${path}`, {
         ...init,
         credentials:
            init.credentials ??
            (config.credentials as RequestCredentials | undefined),
         headers
      });

      if (!response.ok) {
         throw new ApiRequestError(await parseResponseToApiError(response));
      }

      if (response.status === 204) {
         return undefined as T;
      }

      return (await response.json()) as T;
   }

   protected buildPath(
      path: string,
      params: Record<string, unknown | unknown[]> = {}
   ): string {
      const searchParams = new URLSearchParams();
      for (const [key, value] of Object.entries(params)) {
         if (value === undefined || value === null) continue;
         if (Array.isArray(value)) {
            value.forEach((item) => {
               if (item !== undefined && item !== null) {
                  searchParams.append(key, String(item));
               }
            });
         } else {
            searchParams.set(key, String(value));
         }
      }

      const query = searchParams.toString();
      return query ? `${path}?${query}` : path;
   }
}
