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
