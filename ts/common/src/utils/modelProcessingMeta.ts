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
   label: "Local" | "External";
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
           description:
              "The model endpoint is on this machine. Prompts and included data context stay on this machine."
        }
      : {
           label: "External",
           description:
              "Prompts and included schema, samples, query results, and tool outputs are sent to the external model endpoint. The provider or endpoint operator's policies apply."
        };
}
