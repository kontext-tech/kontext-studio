import type { LineChartConfig as LineChartConfigType } from "@kontext-tech/schema";
import React from "react";
import { CartesianChartConfig } from "./CartesianChartConfig";
import type { BaseChartConfigProps } from "./configTypes";

/**
 * Line Chart Configuration Component
 */
export const LineChartConfig: React.FC<
   BaseChartConfigProps<LineChartConfigType>
> = (props) => (
   <CartesianChartConfig
      {...props}
      descriptionKey="descriptions.line"
      axisLabels="axis"
      colorLabelKey="config.series"
      aggregateDefault="none"
      aggregateOrder="noneFirst"
      aggregateOnYChange={false}
   />
);
