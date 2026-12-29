import { translate } from "@kontext-tech/i18n";

const LOCAL_MODEL_HOSTS = new Set(["localhost", "127.0.0.1", "::1", "[::1]"]);
const LOCALLY_HOSTABLE_KINDS = new Set([
   "lm_studio",
   "ollama",
   "openai_compatible"
]);

export function getModelProcessingMeta(
   connectionKind?: string | null,
   endpointBaseUrl?: string | null
): {
   /** Stable discriminator for logic and existing callers. */
   label: "Local" | "External";
   /** Localized label for display. */
   displayLabel: string;
   description: string;
} {
   const endpoint = endpointBaseUrl?.trim();
   let isLocal = false;

   if (LOCALLY_HOSTABLE_KINDS.has(connectionKind ?? "")) {
      if (!endpoint) {
         isLocal =
            connectionKind === "lm_studio" || connectionKind === "ollama";
      } else {
         try {
            isLocal = LOCAL_MODEL_HOSTS.has(new URL(endpoint).hostname);
         } catch {
            isLocal = false;
         }
      }
   }

   return isLocal
      ? {
           label: "Local",
           displayLabel: translate("common", "modelProcessing.local"),
           description: translate("common", "modelProcessing.localDescription")
        }
      : {
           label: "External",
           displayLabel: translate("common", "modelProcessing.external"),
           description: translate(
              "common",
              "modelProcessing.externalDescription"
           )
        };
}
