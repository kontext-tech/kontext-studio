import type {
   ResolvedRouteAccessPolicy,
   RouteAccessPolicy,
   RouteConfig,
   RouteNames,
   RouteNavigationMetadata,
   RoutingContextInfo
} from "@/types";
import { BaseRouteRegistry } from "@kontext-tech/common/utils";
import { matchPath } from "react-router-dom";

export class RouteRegistry extends BaseRouteRegistry<
   RouteNames,
   RouteConfig,
   RoutingContextInfo
> {
   constructor(routeConfigs: Record<RouteNames, RouteConfig>) {
      super(
         routeConfigs,
         (pathPattern, pathname) => matchPath(pathPattern, pathname) !== null
      );
   }

   getNavigationMetadata(
      routeName: RouteNames,
      context?: RoutingContextInfo
   ): RouteNavigationMetadata {
      const routeConfig = this.getRouteConfig(routeName, context);

      return {
         key: routeConfig.key,
         parentKey: routeConfig.parentKey,
         label: routeConfig.label,
         icon: routeConfig.icon,
         visible: routeConfig.visible
      };
   }

   getAccessPolicy(
      routeName: RouteNames,
      context?: RoutingContextInfo
   ): ResolvedRouteAccessPolicy {
      const routeConfig = this.getRawRouteConfig(routeName);
      const policy: RouteAccessPolicy = {
         isPublic: routeConfig.isPublic,
         allowedProjectRoles: routeConfig.allowedProjectRoles,
         allowedSystemRoles: routeConfig.allowedSystemRoles,
         allowedPermissionClaims: routeConfig.allowedPermissionClaims,
         requiredFeatures: routeConfig.requiredFeatures
      };

      return {
         ...policy,
         isPublic:
            typeof policy.isPublic === "function"
               ? policy.isPublic(context || {})
               : policy.isPublic
      };
   }
}
