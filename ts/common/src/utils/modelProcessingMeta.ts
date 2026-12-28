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
              "This model endpoint is on this machine. Prompts and included data stay here."
        }
      : {
           label: "External",
           description:
              "Prompts, schema, samples, query results, and tool outputs go to the external endpoint. Its provider or operator's policies apply."
        };
}
