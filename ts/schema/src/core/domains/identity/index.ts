/**
 * Identity Domain: Central Exports
 *
 * Re-exports all identity-related schemas, types, and constants.
 * This is the public API for the identity domain.
 */

// Shared types and enums
export * from "./types.js";

// User schemas and types
export {
   UpdateUserProfileRequestSchema,
   type UpdateUserProfileRequest
} from "./users.js";

// Role schemas and types
export { UserWithRolesModelSchema, type UserWithRolesModel } from "./roles.js";

// Authentication schemas and types
export { AccessTokenResponseSchema, type AccessTokenResponse } from "./auth.js";

// Setup schemas and types
export {
   SetupRequestSchema,
   SetupStatusResponseSchema,
   type SetupRequest,
   type SetupStatusResponse
} from "./setup.js";
