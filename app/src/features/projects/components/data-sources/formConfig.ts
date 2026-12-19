import type {
   CatalogConnection,
   CatalogConnectionAuthType,
   CatalogConnectionRequest,
   CatalogExecutionMode,
   CatalogProviderDefinition
} from "@kontext-tech/schema";

export type CatalogFormValues = {
   providerKind: string;
   displayName: string;
   description?: string;
   enabled: boolean;
   authType?: CatalogConnectionAuthType;
   executionMode?: CatalogExecutionMode;
   defaultNamespace?: string;
   host?: string;
   port?: number;
   databaseName?: string;
   username?: string;
   databasePath?: string;
   secretRef?: string;
   secretValue?: string;
};

export type ConfigFieldDefinition = {
   name: keyof CatalogFormValues;
   label: string;
   required?: boolean;
   type?: "text" | "number" | "password";
   placeholder?: string;
   columnSpan?: number;
};

type ProviderFormRegistryEntry = {
   defaults: Partial<CatalogFormValues>;
   fields: ConfigFieldDefinition[];
};

const PROVIDER_FORM_REGISTRY: Record<string, ProviderFormRegistryEntry> = {
   duckdb_external: {
      defaults: {
         databasePath: "",
         defaultNamespace: "main"
      },
      fields: [
         {
            name: "databasePath",
            label: "Database Path",
            required: true,
            placeholder: "/path/to/database.duckdb"
         },
         {
            name: "defaultNamespace",
            label: "Default Namespace",
            placeholder: "main",
            columnSpan: 12
         }
      ]
   },
   mysql_external: {
      defaults: {
         host: "localhost",
         port: 3306,
         databaseName: "mysql",
         username: "root",
         defaultNamespace: "default"
      },
      fields: [
         {
            name: "host",
            label: "Host",
            required: true,
            placeholder: "localhost",
            columnSpan: 12
         },
         {
            name: "port",
            label: "Port",
            type: "number",
            placeholder: "3306",
            columnSpan: 12
         },
         {
            name: "databaseName",
            label: "Database",
            required: true,
            placeholder: "mysql",
            columnSpan: 12
         },
         {
            name: "username",
            label: "Username",
            placeholder: "root",
            columnSpan: 12
         },
         {
            name: "defaultNamespace",
            label: "Default Namespace",
            placeholder: "default",
            columnSpan: 12
         }
      ]
   },
   postgresql_external: {
      defaults: {
         host: "localhost",
         port: 5432,
         databaseName: "postgres",
         username: "postgres",
         defaultNamespace: "public"
      },
      fields: [
         {
            name: "host",
            label: "Host",
            required: true,
            placeholder: "localhost",
            columnSpan: 12
         },
         {
            name: "port",
            label: "Port",
            type: "number",
            placeholder: "5432",
            columnSpan: 12
         },
         {
            name: "databaseName",
            label: "Database",
            required: true,
            placeholder: "postgres",
            columnSpan: 12
         },
         {
            name: "username",
            label: "Username",
            placeholder: "postgres",
            columnSpan: 12
         },
         {
            name: "defaultNamespace",
            label: "Default Namespace",
            placeholder: "public",
            columnSpan: 12
         }
      ]
   },
   sqlite_external: {
      defaults: {
         databasePath: "",
         defaultNamespace: "main"
      },
      fields: [
         {
            name: "databasePath",
            label: "Database Path",
            required: true,
            placeholder: "/path/to/database.db"
         },
         {
            name: "defaultNamespace",
            label: "Default Namespace",
            placeholder: "main",
            columnSpan: 12
         }
      ]
   }
};

const getProviderRegistryEntry = (providerKind?: string) =>
   providerKind ? PROVIDER_FORM_REGISTRY[providerKind] : undefined;

const EXECUTION_MODE_LABELS: Record<string, string> = {
   duckdb_federated: "DuckDB federation",
   materialized: "Materialized"
};

export const getProviderFields = (providerKind?: string) =>
   getProviderRegistryEntry(providerKind)?.fields || [];

export const getExecutionModeLabel = (executionMode?: string | null) =>
   EXECUTION_MODE_LABELS[executionMode ?? ""] ||
   executionMode?.split("_").join(" ") ||
   null;

export const getAuthTypeLabel = (authType?: CatalogConnectionAuthType) => {
   if (!authType) {
      return "Default";
   }

   return authType === "secret_ref" ? "Secret" : authType;
};

export const getFormValues = (
   provider: CatalogProviderDefinition | undefined,
   connection?: CatalogConnection | null
): CatalogFormValues => {
   const defaults =
      getProviderRegistryEntry(provider?.providerKind)?.defaults || {};
   const config = connection?.config;

   return {
      providerKind: connection?.providerKind || provider?.providerKind || "",
      displayName: connection?.displayName || provider?.displayName || "",
      description: connection?.description || undefined,
      enabled: connection?.enabled ?? true,
      authType: connection?.authType || provider?.authTypes[0] || undefined,
      executionMode:
         connection?.executionMode || provider?.executionModes[0] || undefined,
      host: config?.host || defaults.host || undefined,
      port: config?.port || defaults.port || undefined,
      databaseName: config?.databaseName || defaults.databaseName || undefined,
      username: config?.username || defaults.username || undefined,
      databasePath: config?.databasePath || defaults.databasePath || undefined,
      defaultNamespace:
         config?.defaultNamespace || defaults.defaultNamespace || undefined,
      secretRef: connection?.secretRef || undefined,
      secretValue: undefined
   };
};

export const buildConnectionRequest = (
   values: CatalogFormValues,
   provider: CatalogProviderDefinition
): CatalogConnectionRequest => {
   const config = {
      host: values.host || undefined,
      port: values.port ?? undefined,
      databaseName: values.databaseName || undefined,
      username: values.username || undefined,
      databasePath: values.databasePath || undefined,
      defaultNamespace: values.defaultNamespace || undefined,
      options: {}
   };

   return {
      providerKind: provider.providerKind,
      connectionKind: provider.connectionKind,
      displayName: values.displayName.trim(),
      description: values.description?.trim() || undefined,
      enabled: values.enabled,
      sourceCategory: provider.sourceCategory,
      authType: values.authType || provider.authTypes[0] || undefined,
      executionMode:
         values.executionMode || provider.executionModes[0] || undefined,
      config,
      secretRef: values.secretRef?.trim() || undefined,
      secretValue: values.secretValue?.trim() || undefined,
      capabilities: provider.capabilities
   };
};
