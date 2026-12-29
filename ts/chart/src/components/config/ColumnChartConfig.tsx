import type { ColumnChartConfig as ColumnChartConfigType } from "@kontext-tech/schema";
import React from "react";
import { CartesianChartConfig } from "./CartesianChartConfig";
import type { BaseChartConfigProps } from "./configTypes";

/**
 * Column Chart Configuration Component
 */
export const ColumnChartConfig: React.FC<
   BaseChartConfigProps<ColumnChartConfigType>
> = (props) => (
   <CartesianChartConfig
      {...props}
      descriptionKey="descriptions.column"
      showStack
      showGroup
   />
);
