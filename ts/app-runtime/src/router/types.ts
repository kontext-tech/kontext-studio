import type {
   BaseLayoutRouteConfig,
   BaseRouteConfig
} from "@kontext-tech/common/utils";
import React from "react";

export interface SharedRouteConfig<
   TRouteName extends string,
   TContext = never
> extends BaseRouteConfig<
   TRouteName,
   React.FC,
   () => React.JSX.Element,
   TContext
> {
   icon?: string | React.ReactNode;
   fullWidth?: boolean;
}

export type SharedLayoutRouteConfig<TRouteConfig extends { layout: React.FC }> =
   BaseLayoutRouteConfig<TRouteConfig>;
