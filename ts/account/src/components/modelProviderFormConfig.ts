import { i18n, translate } from "@kontext-tech/i18n";
import type {
   FoundationModel,
   ModelConnection,
   ModelConnectionCredentialRefs,
   ModelConnectionProviderConfig,
   ModelCredentialRefField,
   ModelProviderConfigField,
   ModelProviderDefinition
} from "@kontext-tech/schema";

export type CredentialFieldName =
   "apiKeyRef" | "accessKeyIdRef" | "secretAccessKeyRef" | "sessionTokenRef";

export const isLocalProcessing = (label: string): boolean => label === "Local";

type CredentialFieldMeta = {
   label: string;
   placeholder: string;
   createHelp: string;
   editHelp: string;
};

type ProviderFormCopy = {
   basicsDescription: string;
   authDescription: string;
   displayNamePlaceholder: string;
   endpointPlaceholder?: string;
};

const VALIDATION_STATE_COLORS: Record<
   string,
   "default" | "error" | "processing" | "success"
> = {
   valid: "success",
   pending: "processing",
   invalid: "error",
   unknown: "default"
};

const VALIDATION_STATE_LABEL_KEYS: Record<string, string> = {
   valid: "validation.ready",
   pending: "validation.pendingState",
   invalid: "validation.invalidState",
   unknown: "validation.unknownState"
};

const PROVIDER_COPY_KINDS = new Set([
   "lm_studio",
   "ollama",
   "openai",
   "anthropic",
   "gemini",
   "bedrock",
   "openrouter",
   "deepseek",
   "ollama_cloud",
   "google_vertex",
   "azure_openai",
   "mistral",
   "openai_compatible"
]);

export function getValidationMeta(validationState?: string | null) {
   const state =
      validationState && validationState in VALIDATION_STATE_COLORS
         ? validationState
         : "unknown";

   return {
      color: VALIDATION_STATE_COLORS[state],
      label: translate(
         "account",
         VALIDATION_STATE_LABEL_KEYS[state] ??
            VALIDATION_STATE_LABEL_KEYS.unknown
      )
   };
}

export function getProviderDefinition(
   providerDefinitions: ModelProviderDefinition[],
   connectionKind?: string | null
) {
   return providerDefinitions.find(
      (definition) => definition.connectionKind === connectionKind
   );
}

function toStringSet<T extends string>(values: T[]): Set<T> {
   return new Set(values.filter(Boolean));
}

export function getEffectiveConfigFields(
   providerDefinition?: ModelProviderDefinition
): {
   required: Set<ModelProviderConfigField>;
   optional: Set<ModelProviderConfigField>;
} {
   return {
      required: toStringSet(providerDefinition?.requiredConfigFields ?? []),
      optional: toStringSet(providerDefinition?.optionalConfigFields ?? [])
   };
}

export function getEffectiveCredentialFields(
   providerDefinition?: ModelProviderDefinition
): {
   required: Set<ModelCredentialRefField>;
   optional: Set<ModelCredentialRefField>;
} {
   return {
      required: toStringSet(providerDefinition?.requiredCredentialFields ?? []),
      optional: toStringSet(providerDefinition?.optionalCredentialFields ?? [])
   };
}

export function getVisibleCredentialFields(
   providerDefinition?: ModelProviderDefinition
): CredentialFieldName[] {
   const effectiveFields = getEffectiveCredentialFields(providerDefinition);
   const orderedFields: CredentialFieldName[] = [
      "apiKeyRef",
      "accessKeyIdRef",
      "secretAccessKeyRef",
      "sessionTokenRef"
   ];
   return orderedFields.filter(
      (field) =>
         effectiveFields.required.has(field) ||
         effectiveFields.optional.has(field)
   );
}

export function getDefaultEndpointBaseUrl(
   providerDefinition?: ModelProviderDefinition
): string | undefined {
   return providerDefinition?.defaultEndpointBaseUrl || undefined;
}

export function getProviderFormCopy(
   connectionKind?: string | null
): ProviderFormCopy {
   const kind =
      connectionKind && PROVIDER_COPY_KINDS.has(connectionKind)
         ? connectionKind
         : "openai_compatible";
   const base = `providerCopy.${kind}`;
   const endpointPlaceholderKey = `${base}.endpointPlaceholder`;

   return {
      basicsDescription: translate("account", `${base}.basicsDescription`),
      authDescription: translate("account", `${base}.authDescription`),
      displayNamePlaceholder: translate(
         "account",
         `${base}.displayNamePlaceholder`
      ),
      endpointPlaceholder: i18n.exists(endpointPlaceholderKey, {
         ns: "account"
      })
         ? translate("account", endpointPlaceholderKey)
         : undefined
   };
}

export function getCredentialFieldMeta(
   fieldName: CredentialFieldName
): CredentialFieldMeta {
   const base = `credentials.${fieldName}`;

   return {
      label: translate("account", `${base}.label`),
      placeholder: translate("account", `${base}.placeholder`),
      createHelp: translate("account", `${base}.createHelp`),
      editHelp: translate("account", `${base}.editHelp`)
   };
}

function getCredentialLabel(fieldName: CredentialFieldName): string {
   return translate("account", `credentials.${fieldName}.label`);
}

export function getConfiguredCredentialLabels(
   connection?: ModelConnection | null
): string[] {
   const labels: string[] = [];
   const credentialRefs = connection?.credentialRefs;
   if (credentialRefs?.apiKeyRef || connection?.secretRef) {
      labels.push(getCredentialLabel("apiKeyRef"));
   }
   if (credentialRefs?.accessKeyIdRef) {
      labels.push(getCredentialLabel("accessKeyIdRef"));
   }
   if (credentialRefs?.secretAccessKeyRef) {
      labels.push(getCredentialLabel("secretAccessKeyRef"));
   }
   if (credentialRefs?.sessionTokenRef) {
      labels.push(getCredentialLabel("sessionTokenRef"));
   }
   return labels;
}

function modelSupportsProvider(
   model: FoundationModel,
   connectionKind?: string | null
) {
   const supportedKinds = new Set<string>(model.supportedConnectionKinds ?? []);
   return (
      supportedKinds.size === 0 ||
      !connectionKind ||
      supportedKinds.has(connectionKind)
   );
}

export function filterFoundationModelsForProvider(
   models: FoundationModel[],
   connectionKind?: string | null
) {
   return models.filter((model) =>
      modelSupportsProvider(model, connectionKind)
   );
}

export function getProviderLabel(
   connectionKind: string,
   providerDefinitions: ModelProviderDefinition[]
) {
   return (
      getProviderDefinition(providerDefinitions, connectionKind)?.displayName ||
      connectionKind
   );
}

export function pruneProviderConfig(
   providerConfig: ModelConnectionProviderConfig | undefined,
   providerDefinition?: ModelProviderDefinition
): ModelConnectionProviderConfig | undefined {
   if (!providerConfig) {
      return undefined;
   }
   const effectiveFields = getEffectiveConfigFields(providerDefinition);
   const visibleFields = new Set([
      ...effectiveFields.required,
      ...effectiveFields.optional
   ]);

   const nextConfig: ModelConnectionProviderConfig = {};
   if (
      (visibleFields.has("endpointBaseUrl") ||
         providerDefinition?.supportsCustomEndpoint) &&
      providerConfig.endpointBaseUrl
   ) {
      nextConfig.endpointBaseUrl = providerConfig.endpointBaseUrl;
   }
   if (visibleFields.has("region") && providerConfig.region) {
      nextConfig.region = providerConfig.region;
   }
   if (visibleFields.has("projectId") && providerConfig.projectId) {
      nextConfig.projectId = providerConfig.projectId;
   }
   if (visibleFields.has("location") && providerConfig.location) {
      nextConfig.location = providerConfig.location;
   }
   if (visibleFields.has("apiVersion") && providerConfig.apiVersion) {
      nextConfig.apiVersion = providerConfig.apiVersion;
   }

   return Object.keys(nextConfig).length > 0 ? nextConfig : undefined;
}

export function pruneCredentialRefs(
   credentialRefs: Partial<ModelConnectionCredentialRefs> | undefined,
   providerDefinition?: ModelProviderDefinition
): ModelConnectionCredentialRefs | undefined {
   if (!credentialRefs) {
      return undefined;
   }
   const visibleFields = new Set(
      getVisibleCredentialFields(providerDefinition)
   );
   const nextRefs: ModelConnectionCredentialRefs = {};

   if (visibleFields.has("apiKeyRef") && credentialRefs.apiKeyRef) {
      nextRefs.apiKeyRef = credentialRefs.apiKeyRef;
   }
   if (visibleFields.has("accessKeyIdRef") && credentialRefs.accessKeyIdRef) {
      nextRefs.accessKeyIdRef = credentialRefs.accessKeyIdRef;
   }
   if (
      visibleFields.has("secretAccessKeyRef") &&
      credentialRefs.secretAccessKeyRef
   ) {
      nextRefs.secretAccessKeyRef = credentialRefs.secretAccessKeyRef;
   }
   if (visibleFields.has("sessionTokenRef") && credentialRefs.sessionTokenRef) {
      nextRefs.sessionTokenRef = credentialRefs.sessionTokenRef;
   }

   return Object.keys(nextRefs).length > 0 ? nextRefs : undefined;
}
