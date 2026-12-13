/**
 * System role names recognized by the frontend permission layer.
 */

/**
 * System role values as constants
 */
export const SYSTEM_ROLES = {
   ADMINISTRATOR: "Administrator",
   DATA_LAKE_OPERATOR: "Data Lake Operator",
   PYTHON_JOB_EXECUTOR: "Python Job Executor",
   READONLY_ADMIN: "Readonly Admin",
   RESOURCE_PROFILER: "Resource Profiler",
   USER: "User"
} as const;

/**
 * Type for system role values
 */
export type SystemRole = (typeof SYSTEM_ROLES)[keyof typeof SYSTEM_ROLES];

/**
 * Colors associated with each system role for consistent styling
 * All roles use default for consistent and neutral styling
 */
export const SYSTEM_ROLE_COLORS: Record<SystemRole, string> = {
   [SYSTEM_ROLES.ADMINISTRATOR]: "default",
   [SYSTEM_ROLES.DATA_LAKE_OPERATOR]: "default",
   [SYSTEM_ROLES.PYTHON_JOB_EXECUTOR]: "default",
   [SYSTEM_ROLES.READONLY_ADMIN]: "default",
   [SYSTEM_ROLES.RESOURCE_PROFILER]: "default",
   [SYSTEM_ROLES.USER]: "default"
};

/**
 * Display names for system roles
 */
export const SYSTEM_ROLE_DISPLAY_NAMES: Record<SystemRole, string> = {
   [SYSTEM_ROLES.ADMINISTRATOR]: "Administrator",
   [SYSTEM_ROLES.DATA_LAKE_OPERATOR]: "Data Lake Operator",
   [SYSTEM_ROLES.PYTHON_JOB_EXECUTOR]: "Python Job Executor",
   [SYSTEM_ROLES.READONLY_ADMIN]: "Readonly Admin",
   [SYSTEM_ROLES.RESOURCE_PROFILER]: "Resource Profiler",
   [SYSTEM_ROLES.USER]: "User"
};
