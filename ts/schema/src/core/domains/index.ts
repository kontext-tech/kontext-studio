import type { z } from "zod";

export type CoreDomainSchemaRegistration = {
   /**
    * Global schema id. Must be stable; it drives OpenAPI component names and downstream codegen.
    */
   id: string;
   schema: z.ZodTypeAny;
};

/**
 * Core Domains: Central Exports
 *
 * Re-exports all domain schemas from the Zod-first authored schemas.
 * This is the single source of truth for the shared core schemas.
 */

// Identity Domain (Phase 2.1) ✅
export * from "./identity/index.js";

// Shared base and platform-facing models
export * from "./base/index.js";
export * from "./events/index.js";
export * from "./infrastructure/index.js";
export * from "./jobs/index.js";
export * from "./knowledge/index.js";
export * from "./pagination.js";
export * from "./projects/index.js";

/**
 * Domain Export Mapping
 *
 * This object provides a mapping of schema names to their Zod schemas
 * for use in the refresh-schemas (export-schemas.mjs) consolidation script.
 */
import * as Base from "./base/index.js";
import * as Events from "./events/index.js";
import * as Identity from "./identity/index.js";
import * as Infrastructure from "./infrastructure/index.js";
import * as Jobs from "./jobs/index.js";
import * as Knowledge from "./knowledge/index.js";
import * as Pagination from "./pagination.js";
import * as Projects from "./projects/index.js";

/**
 * Complete Core Domain Registry
 *
 * All hand-authored Zod-first schemas organized by domain.
 * This is the single source of truth for the shared core schemas.
 */
export const CORE_DOMAIN_SCHEMAS: CoreDomainSchemaRegistration[] = [
   // Identity Domain
   { id: "UserType", schema: Identity.UserTypeSchema },
   { id: "UserDetailsModel", schema: Identity.UserDetailsModelSchema },
   { id: "UserNavModel", schema: Identity.UserNavModelSchema },
   { id: "UserWithRolesModel", schema: Identity.UserWithRolesModelSchema },
   { id: "AccessTokenResponse", schema: Identity.AccessTokenResponseSchema },
   { id: "SetupRequest", schema: Identity.SetupRequestSchema },
   {
      id: "SetupStatusResponse",
      schema: Identity.SetupStatusResponseSchema
   },
   // Projects Domain
   { id: "AccessLevel", schema: Projects.AccessLevelSchema },
   { id: "ProjectFeature", schema: Projects.ProjectFeatureSchema },
   { id: "CreateProjectRequest", schema: Projects.CreateProjectRequestSchema },
   { id: "UpdateProjectRequest", schema: Projects.UpdateProjectRequestSchema },
   { id: "ProjectNavModel", schema: Projects.ProjectNavModelSchema },
   { id: "ProjectModel", schema: Projects.ProjectModelSchema },
   {
      id: "UpdateProjectConfigurationRequest",
      schema: Projects.UpdateProjectConfigurationRequestSchema
   },
   {
      id: "ProjectConfiguration",
      schema: Projects.ProjectConfigurationSchema
   },
   {
      id: "ProjectFileTypeConfig",
      schema: Projects.ProjectFileTypeConfigSchema
   },

   // Knowledge
   { id: "OkfConcept", schema: Knowledge.OkfConceptSchema },
   { id: "OkfConceptView", schema: Knowledge.OkfConceptViewSchema },
   { id: "OkfTrustTier", schema: Knowledge.OkfTrustTierSchema },
   { id: "OkfAttestation", schema: Knowledge.OkfAttestationSchema },
   { id: "OkfProvenanceActor", schema: Knowledge.OkfProvenanceActorSchema },
   { id: "OkfSource", schema: Knowledge.OkfSourceSchema },

   // Infrastructure
   {
      id: "ModelAdapterType",
      schema: Infrastructure.ModelAdapterTypeSchema
   },
   {
      id: "ModelConnectionSourceType",
      schema: Infrastructure.ModelConnectionSourceTypeSchema
   },
   {
      id: "ModelConnectionKind",
      schema: Infrastructure.ModelConnectionKindSchema
   },
   {
      id: "ModelValidationState",
      schema: Infrastructure.ModelValidationStateSchema
   },
   {
      id: "ModelAvailability",
      schema: Infrastructure.ModelAvailabilitySchema
   },
   {
      id: "ModelReasoningEffort",
      schema: Infrastructure.ModelReasoningEffortSchema
   },
   {
      id: "ModelProviderConfigField",
      schema: Infrastructure.ModelProviderConfigFieldSchema
   },
   {
      id: "ModelCredentialRefField",
      schema: Infrastructure.ModelCredentialRefFieldSchema
   },
   {
      id: "ModelProviderDefinition",
      schema: Infrastructure.ModelProviderDefinitionSchema
   },
   {
      id: "ModelConnectionProviderConfig",
      schema: Infrastructure.ModelConnectionProviderConfigSchema
   },
   {
      id: "ModelConnectionCredentialRefs",
      schema: Infrastructure.ModelConnectionCredentialRefsSchema
   },
   { id: "FoundationModel", schema: Infrastructure.FoundationModelSchema },
   { id: "ModelConnection", schema: Infrastructure.ModelConnectionSchema },
   {
      id: "ModelConnectionValidationResult",
      schema: Infrastructure.ModelConnectionValidationResultSchema
   },
   { id: "ModelCatalogEntry", schema: Infrastructure.ModelCatalogEntrySchema },
   {
      id: "FileTypeConfiguration",
      schema: Infrastructure.FileTypeConfigurationSchema
   },
   {
      id: "CatalogConnectionKind",
      schema: Infrastructure.CatalogConnectionKindSchema
   },
   {
      id: "CatalogSourceCategory",
      schema: Infrastructure.CatalogSourceCategorySchema
   },
   {
      id: "CatalogConnectionAuthType",
      schema: Infrastructure.CatalogConnectionAuthTypeSchema
   },
   {
      id: "CatalogExecutionMode",
      schema: Infrastructure.CatalogExecutionModeSchema
   },
   {
      id: "CatalogSourceKind",
      schema: Infrastructure.CatalogSourceKindSchema
   },
   {
      id: "CatalogEntityType",
      schema: Infrastructure.CatalogEntityTypeSchema
   },
   {
      id: "CatalogConnectionCapabilities",
      schema: Infrastructure.CatalogConnectionCapabilitiesSchema
   },
   {
      id: "CatalogConnectionConfig",
      schema: Infrastructure.CatalogConnectionConfigSchema
   },
   {
      id: "CatalogConnection",
      schema: Infrastructure.CatalogConnectionSchema
   },
   {
      id: "CatalogConnectionRequest",
      schema: Infrastructure.CatalogConnectionRequestSchema
   },
   {
      id: "CatalogNamespaceSummary",
      schema: Infrastructure.CatalogNamespaceSummarySchema
   },
   {
      id: "CatalogColumn",
      schema: Infrastructure.CatalogColumnSchema
   },
   {
      id: "CatalogEntitySummary",
      schema: Infrastructure.CatalogEntitySummarySchema
   },
   {
      id: "CatalogEntityDetail",
      schema: Infrastructure.CatalogEntityDetailSchema
   },
   {
      id: "CatalogSyncStatus",
      schema: Infrastructure.CatalogSyncStatusSchema
   },
   {
      id: "CatalogConnectionValidationResult",
      schema: Infrastructure.CatalogConnectionValidationResultSchema
   },
   {
      id: "CatalogProviderDefinition",
      schema: Infrastructure.CatalogProviderDefinitionSchema
   },

   // Base / Shared
   { id: "BaseModel", schema: Base.BaseModelSchema },
   { id: "SiteConfigResponse", schema: Base.SiteConfigResponseSchema },
   { id: "PythonPackageSource", schema: Base.PythonPackageSourceSchema },
   {
      id: "PythonEnvironmentPackage",
      schema: Base.PythonEnvironmentPackageSchema
   },
   { id: "PythonEnvironmentInfo", schema: Base.PythonEnvironmentInfoSchema },
   {
      id: "InstallPythonPackagesRequest",
      schema: Base.InstallPythonPackagesRequestSchema
   },
   { id: "FileAccessSettings", schema: Base.FileAccessSettingsSchema },
   {
      id: "UpdateFileAccessSettingsRequest",
      schema: Base.UpdateFileAccessSettingsRequestSchema
   },
   { id: "DatasetProfile", schema: Base.DatasetProfileSchema },
   { id: "DatasetDownloadState", schema: Base.DatasetDownloadStateSchema },
   { id: "SampleDatasetStatus", schema: Base.SampleDatasetStatusSchema },
   { id: "SampleDataSettings", schema: Base.SampleDataSettingsSchema },
   {
      id: "RestoreSampleProjectRequest",
      schema: Base.RestoreSampleProjectRequestSchema
   },
   {
      id: "DownloadDatasetRequest",
      schema: Base.DownloadDatasetRequestSchema
   },
   { id: "ProblemTypes", schema: Base.ProblemTypesSchema },
   { id: "FileFormatType", schema: Base.FileFormatTypeSchema },
   { id: "IFormFile", schema: Base.IFormFileSchema },
   { id: "ProblemDetails", schema: Base.ProblemDetailsSchema },
   {
      id: "HttpValidationProblemDetails",
      schema: Base.HttpValidationProblemDetailsSchema
   },

   // Events
   { id: "EventType", schema: Events.EventTypeSchema },
   { id: "ChannelType", schema: Events.ChannelTypeSchema },

   // Jobs
   { id: "JobCategory", schema: Jobs.JobCategorySchema },
   { id: "JobExecutionRuntime", schema: Jobs.JobExecutionRuntimeSchema },
   { id: "JobParameterType", schema: Jobs.JobParameterTypeSchema },
   { id: "JobRetryStrategy", schema: Jobs.JobRetryStrategySchema },
   { id: "JobRunStatus", schema: Jobs.JobRunStatusSchema },
   { id: "JobTriggerType", schema: Jobs.JobTriggerTypeSchema },
   { id: "TriggerActorType", schema: Jobs.TriggerActorTypeSchema },
   { id: "TriggerActorModel", schema: Jobs.TriggerActorModelSchema },
   { id: "LogLevel", schema: Jobs.LogLevelSchema },
   { id: "ExecutionRunKind", schema: Jobs.ExecutionRunKindSchema },
   { id: "ExecutionRunStatus", schema: Jobs.ExecutionRunStatusSchema },
   { id: "JobModel", schema: Jobs.JobModelSchema },
   { id: "CreateJobRequest", schema: Jobs.CreateJobRequestSchema },
   { id: "JobTriggerModel", schema: Jobs.JobTriggerModelSchema },
   { id: "JobRunModel", schema: Jobs.JobRunModelSchema },
   { id: "ExecutionRunModel", schema: Jobs.ExecutionRunModelSchema },
   { id: "JobRunLogModel", schema: Jobs.JobRunLogModelSchema },
   { id: "ExecutionLogModel", schema: Jobs.ExecutionLogModelSchema },
   { id: "ExecutionEventModel", schema: Jobs.ExecutionEventModelSchema },
   { id: "ResetJobRunsRequest", schema: Jobs.ResetJobRunsRequestSchema },
   {
      id: "ExecutionRunInputRequest",
      schema: Jobs.ExecutionRunInputRequestSchema
   },
   {
      id: "ExecutionRunCancelRequest",
      schema: Jobs.ExecutionRunCancelRequestSchema
   },
   {
      id: "UpdateJobRunStatusRequest",
      schema: Jobs.UpdateJobRunStatusRequestSchema
   },
   {
      id: "UpdateJobRunProgressRequest",
      schema: Jobs.UpdateJobRunProgressRequestSchema
   },
   {
      id: "UpdateJobRunWorkerRequest",
      schema: Jobs.UpdateJobRunWorkerRequestSchema
   },
   {
      id: "AddJobRunLogRequest",
      schema: Jobs.AddJobRunLogRequestSchema
   },
   { id: "JobResetResponse", schema: Jobs.JobResetResponseSchema },
   {
      id: "UnifiedJobParameterModel",
      schema: Jobs.UnifiedJobParameterModelSchema
   },
   { id: "UnifiedJobTypeModel", schema: Jobs.UnifiedJobTypeModelSchema },

   // Paginated Responses (Zod-first, using explicit refs to prevent ItemsInner generation)
   {
      id: "PaginatedListOfJobRunModel",
      schema: Pagination.PaginatedListOfJobRunModelSchema
   },
   {
      id: "PaginatedListOfProjectModel",
      schema: Pagination.PaginatedListOfProjectModelSchema
   }
];
