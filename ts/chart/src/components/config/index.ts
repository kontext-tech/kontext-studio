// Chart configuration component mapping
import React from "react";
import type { ChartConfig, Field } from "../../types";
import { AreaChartConfig } from "./AreaChartConfig";
import { BarChartConfig } from "./BarChartConfig";
import { BoxChartConfig } from "./BoxChartConfig";
import { ColumnChartConfig } from "./ColumnChartConfig";
import type { BaseChartConfigProps } from "./configTypes";
import { DualAxesChartConfig } from "./DualAxesChartConfig";
import { FunnelChartConfig } from "./FunnelChartConfig";
import { HeatMapChartConfig } from "./HeatMapChartConfig";
import { HistogramChartConfig } from "./HistogramChartConfig";
import { LineChartConfig } from "./LineChartConfig";
import { MapChartConfig } from "./MapChartConfig";
import { PieChartConfig } from "./PieChartConfig";
import { RadarChartConfig } from "./RadarChartConfig";
import { ScatterChartConfig } from "./ScatterChartConfig";

type ChartConfigComponent = React.ComponentType<BaseChartConfigProps>;

const CHART_CONFIG_COMPONENTS: Record<
   ChartConfig["chartType"],
   ChartConfigComponent
> = {
   line: LineChartConfig as unknown as ChartConfigComponent,
   area: AreaChartConfig as unknown as ChartConfigComponent,
   bar: BarChartConfig as unknown as ChartConfigComponent,
   box: BoxChartConfig as unknown as ChartConfigComponent,
   column: ColumnChartConfig as unknown as ChartConfigComponent,
   pie: PieChartConfig as unknown as ChartConfigComponent,
   scatter: ScatterChartConfig as unknown as ChartConfigComponent,
   dualAxes: DualAxesChartConfig as unknown as ChartConfigComponent,
   funnel: FunnelChartConfig as unknown as ChartConfigComponent,
   heatmap: HeatMapChartConfig as unknown as ChartConfigComponent,
   histogram: HistogramChartConfig as unknown as ChartConfigComponent,
   radar: RadarChartConfig as unknown as ChartConfigComponent,
   map: MapChartConfig as unknown as ChartConfigComponent
};

/**
 * Type-safe factory function to create chart configuration components
 * @param config - Chart configuration containing the chart type
 * @param availableColumns - Available data fields
 * @param onChange - Configuration change handler
 * @param readonly - Whether the component is readonly
 * @returns JSX element for the appropriate chart configuration component
 */
export function createChartConfigComponent(
   config: ChartConfig,
   availableColumns: Field[],
   onChange: (updates: Partial<ChartConfig>) => void,
   readonly?: boolean
): React.ReactNode {
   const Component = CHART_CONFIG_COMPONENTS[config.chartType];
   if (!Component) {
      console.error(`Unsupported chart type: ${config.chartType}`);
      return null;
   }

   return React.createElement(Component, {
      config,
      availableColumns,
      onChange,
      readonly
   });
}
