import { type AreaChartConfig } from "./area-chart";
import { type BarChartConfig } from "./bar-chart";
import { type BoxChartConfig, type BoxChartConfigLegend } from "./box-chart";
import { MARK_TYPES } from "./base";
import { type ColumnChartConfig } from "./column-chart";
import { type DualAxesChartConfig } from "./dual-axes-chart";
import { type FunnelChartConfig } from "./funnel-chart";
import { type HeatMapConfig } from "./heat-map";
import { type HistogramChartConfig } from "./histogram-chart";
import { type LineChartConfig } from "./line-chart";
import { type MapChartConfig } from "./map-chart";
import { type PieChartConfig } from "./pie-chart";
import { type RadarChartConfig } from "./radar-chart";
import { type ScatterChartConfig } from "./scatter-chart";

export type {
   AreaChartConfig,
   BarChartConfig,
   BoxChartConfig,
   BoxChartConfigLegend,
   ColumnChartConfig,
   DualAxesChartConfig,
   FunnelChartConfig,
   HeatMapConfig as HeatmapChartConfig,
   HeatMapConfig,
   HistogramChartConfig,
   LineChartConfig,
   MapChartConfig,
   PieChartConfig,
   RadarChartConfig,
   ScatterChartConfig
};

export { MARK_TYPES };

export {
   AggregateMethod,
   AggregateMethodSchema,
   AggregateSchema,
   chartGroupConfigSchema,
   chartGroupConfigSchema as ChartGroupConfigSchema,
   chartStackConfigSchema,
   chartStackConfigSchema as ChartStackConfigSchema,
   ChartType,
   ChartTypeSchema,
   ColorPalette,
   ColorPaletteSchema,
   ConnectNullsObjectSchema,
   ConnectNullsSchema,
   MarkTypes,
   MarkTypesSchema,
   NumberFormat,
   NumberFormatSchema,
   type ChartGroupConfig,
   type ChartStackConfig,
   type ConnectNulls,
   type ConnectNullsObject
} from "./base";

export {
   areaChartSchema as AreaChartConfigSchema,
   areaChartSchema
} from "./area-chart";
export {
   barChartSchema as BarChartConfigSchema,
   barChartSchema
} from "./bar-chart";
export {
   boxChartSchema as BoxChartConfigSchema,
   BoxChartType,
   boxChartSchema,
   BoxChartConfigLegendSchema,
   BoxChartTypeSchema
} from "./box-chart";
export {
   columnChartSchema as ColumnChartConfigSchema,
   columnChartSchema
} from "./column-chart";
export {
   dualAxesChartSchema as DualAxesChartConfigSchema,
   dualAxesChartSchema
} from "./dual-axes-chart";
export {
   funnelChartSchema as FunnelChartConfigSchema,
   funnelChartSchema
} from "./funnel-chart";
export {
   heatMapSchema as HeatmapChartConfigSchema,
   heatMapSchema
} from "./heat-map";
export {
   histogramChartSchema as HistogramChartConfigSchema,
   histogramChartSchema
} from "./histogram-chart";
export {
   lineChartSchema as LineChartConfigSchema,
   lineChartSchema
} from "./line-chart";
export {
   mapChartSchema as MapChartConfigSchema,
   mapChartSchema,
   MapLevelSchema,
   MapSourceSchema
} from "./map-chart";
export {
   pieChartSchema as PieChartConfigSchema,
   pieChartSchema
} from "./pie-chart";
export {
   radarChartSchema as RadarChartConfigSchema,
   RadarCoordinateType,
   radarChartSchema,
   RadarCoordinateTypeSchema
} from "./radar-chart";
export {
   scatterChartSchema as ScatterChartConfigSchema,
   scatterChartSchema
} from "./scatter-chart";

export * from "./document";
export { DualAxesChartType, DualAxesChartTypeSchema } from "./dual-axes-chart";
export * from "./spec";
