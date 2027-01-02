// Context & hook
export {
   PermissionContext,
   usePermissionContext
} from "./context/PermissionContext";
export type { PermissionContextValue } from "./context/PermissionContext";
export {
   createPermissionContextValue,
   type ResolvedPermissionProviderState,
   type ResolvedRoutePermission
} from "./context/CreatePermissionProvider";

// Components
export { default as AuthenticatedRoute } from "./components/AuthenticatedRoute";
export { default as AccessDeniedAlert } from "./components/AccessDeniedAlert";
export type { AccessDeniedAlertProps } from "./components/AccessDeniedAlert";
export { default as SignInButton } from "./components/SignInButton";
export type { SignInButtonProps } from "./components/SignInButton";

// Types
export type { PermissionProps } from "./permissionTypes";

// Utils
export {
   evaluateExplicitUserAccess,
   evaluatePermission,
   evaluatePermissionClaims,
   evaluateProjectRoles,
   evaluateRequiredFeatures,
   evaluateSystemRoles,
   shouldRequireAuthentication,
   type PermissionCheckOptions,
   type PermissionEvaluationContext
} from "./utils/permissionEvaluator";
export { ProjectPermissionUtils } from "./utils/projectPermissionUtils";

export * from "./AuthService";
export * from "./LocalSetupService";
export * from "./constants/queryParams";
export * from "./constants/permissionClaims";
export * from "./constants/systemRoles";
export * from "./constants/projectRole";
export * from "./utils/navigationUtils";
export * from "./utils/commonRoleGroups";
export * from "./utils/systemRoleUtils";
export * from "./utils/createApiErrorHandler";
