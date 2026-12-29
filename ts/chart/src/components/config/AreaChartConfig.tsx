import type { AreaChartConfig as AreaChartConfigType } from "@kontext-tech/schema";
import React from "react";
import { CartesianChartConfig } from "./CartesianChartConfig";
import type { BaseChartConfigProps } from "./configTypes";

/**
 * Area Chart Configuration Component
 */
export const AreaChartConfig: React.FC<
   BaseChartConfigProps<AreaChartConfigType>
> = (props) => (
   <CartesianChartConfig
      {...props}
      descriptionKey="descriptions.area"
      axisLabels="axis"
      colorLabelKey="config.series"
      showStack
   />
);
