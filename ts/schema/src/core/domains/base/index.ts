import { z } from "zod";
export * from "./types.js";

/**
 * Core Domain: Base / Shared Models
 */

export const BaseModelSchema = z
   .object({
      id: z.guid()
   })
   .describe("Base Model");

export type BaseModel = z.infer<typeof BaseModelSchema>;

/**
 * Core Domain: Site Config Response
 *
 * Lightweight site configuration returned by the /host/config endpoint.
 * Contains feature flags and display settings.
 */
export const SiteConfigResponseSchema = z
   .object({
      siteName: z.string(),
      defaultProjectCode: z.string().nullable().optional(),
      authEnabled: z.boolean(),
      registrationEnabled: z.boolean(),
      features: z.array(z.string()).default([]),
      /**
       * When set, the frontend should redirect unauthenticated users to this URL
       * for first-time setup. Null means setup is already complete or not applicable.
       * The server controls this URL so it can change the setup path without frontend
       * rebuild (e.g. cloud onboarding flows vs. local CLI setup wizard).
       */
      setupUrl: z.string().nullable().optional()
   })
   .describe("Site Config Response");

export type SiteConfigResponse = z.infer<typeof SiteConfigResponseSchema>;

/**
 * Server-advertised site-level feature flags.
 *
 * The server returns the subset it supports in `SiteConfigResponse.features`.
 * Frontend code checks membership rather than branching on `isLocalMode()`,
 * so new capabilities can be toggled server-side without a frontend redeploy.
 *
 * Usage:
 *   siteConfig.features.includes(SiteFeature.LOCAL_MODE)
 */
export const SiteFeature = {
   /** App is running in local (self-hosted / offline) mode. */
   LOCAL_MODE: "local-mode",
   /** Executable AI model connection management is available. */
   MODEL_CONNECTIONS: "model-connections",
   /** Managed Python runtime metadata page is available. */
   PYTHON_ENVIRONMENT: "python-environment"
} as const;

export type SiteFeature = (typeof SiteFeature)[keyof typeof SiteFeature];

export const PythonEnvironmentPackageSchema = z
   .object({
      name: z.string(),
      version: z.string(),
      spec: z.string(),
      /** True when the user installed the package on top of the shipped runtime. */
      userInstalled: z.boolean().default(false)
   })
   .describe("Managed Python environment package");

export type PythonEnvironmentPackage = z.infer<
   typeof PythonEnvironmentPackageSchema
>;

export const PythonPackageSourceSchema = z.enum(["configured", "installed"]);

export type PythonPackageSource = z.infer<typeof PythonPackageSourceSchema>;
export const PythonPackageSource = PythonPackageSourceSchema.enum;

export const InstallPythonPackagesRequestSchema = z
   .object({
      specs: z
         .array(z.string())
         .min(1)
         .max(20)
         .describe(
            "Distribution names, optionally with extras or an ==version pin"
         )
   })
   .describe(
      "Request to install extra packages into the managed Python runtime"
   );

export type InstallPythonPackagesRequest = z.infer<
   typeof InstallPythonPackagesRequestSchema
>;

export const PythonEnvironmentInfoSchema = z
   .object({
      available: z.boolean(),
      initialized: z.boolean(),
      displayLabel: z.string(),
      backend: z.string(),
      runtimeProfile: z.string(),
      pythonVersion: z.string(),
      packageSource: z.lazy(() => PythonPackageSourceSchema),
      packages: z.array(PythonEnvironmentPackageSchema).default([])
   })
   .describe("Managed Python environment metadata");

export type PythonEnvironmentInfo = z.infer<typeof PythonEnvironmentInfoSchema>;

export const FileAccessSettingsSchema = z
   .object({
      storageRoot: z
         .string()
         .describe("Managed storage directory that is always accessible"),
      allowedPaths: z
         .array(z.string())
         .default([])
         .describe(
            "Files or folders the user granted through the local Settings UI"
         ),
      environmentPaths: z
         .array(z.string())
         .default([])
         .describe(
            "Files or folders added through KONTEXT_ALLOWED_PATHS (read-only)"
         )
   })
   .describe("Local file access settings");

export type FileAccessSettings = z.infer<typeof FileAccessSettingsSchema>;

export const UpdateFileAccessSettingsRequestSchema = z
   .object({
      allowedPaths: z
         .array(z.string())
         .describe("Absolute file or folder paths Kontext may read and write")
   })
   .describe("Request to replace the user-managed allowed paths");

export type UpdateFileAccessSettingsRequest = z.infer<
   typeof UpdateFileAccessSettingsRequestSchema
>;
