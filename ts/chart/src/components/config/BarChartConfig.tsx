import type { BarChartConfig as BarChartConfigType } from "@kontext-tech/schema";
import React from "react";
import { CartesianChartConfig } from "./CartesianChartConfig";
import type { BaseChartConfigProps } from "./configTypes";

/**
 * Bar Chart Configuration Component
 */
export const BarChartConfig: React.FC<
   BaseChartConfigProps<BarChartConfigType>
> = (props) => (
   <CartesianChartConfig
      {...props}
      descriptionKey="descriptions.bar"
      showStack
      showGroup
   />
);
