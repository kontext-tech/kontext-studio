/**
 * Chart configuration converters
 * Utilities to convert Kontext chart configs to Ant Design Charts format
 */

import type {
   AreaChartConfig,
   BarChartConfig,
   BoxChartConfig,
   ChartConfig,
   ColumnChartConfig,
   DualAxesChartConfig,
   FunnelChartConfig,
   HeatMapConfig,
   HistogramChartConfig,
   LineChartConfig,
   NumberFormat,
   PieChartConfig,
   RadarChartConfig,
   ScatterChartConfig
} from "@kontext-tech/schema";
import { aggregateData } from "@kontext-tech/common/utils";
import { getChartAggregatedData } from "../utils/dataAggregation";
import { createNumberFormatter, formatValue } from "../utils/formatUtils";

function fieldValues(data: unknown, field: string | undefined): number[] {
   if (!field || !Array.isArray(data)) return [];
   return data
      .map((row) => {
         if (!row || typeof row !== "object") return NaN;
         return Number((row as Record<string, unknown>)[field]);
      })
      .filter((value) => Number.isFinite(value));
}

/**
 * Helper to create scale configuration for number formatting.
 * G2 keys scale options by channel name (x, y, size, color), not field name.
 */
function createNumberScale(
   channels: { channel: string; field: string | undefined }[],
   format: NumberFormat = "short",
   data?: unknown
) {
   const scale: Record<string, unknown> = {};
   channels.forEach(({ channel, field }) => {
      if (field) {
         scale[channel] = {
            formatter: createNumberFormatter(format, fieldValues(data, field))
         };
      }
   });
   return scale;
}

/**
 * Merge user-provided scale options (which may be keyed by field or channel)
 * with the channel-keyed number formatter.
 */
function mergeUserScale(
   channel: string,
   field: string | undefined,
   format: NumberFormat | undefined,
   data: unknown,
   userScale?: Record<string, unknown>
) {
   const scale: Record<string, unknown> = {};
   if (userScale) {
      Object.entries(userScale).forEach(([key, value]) => {
         const targetKey = field && key === field ? channel : key;
         const existing = scale[targetKey];
         scale[targetKey] =
            isScaleConfigRecord(existing) && isScaleConfigRecord(value)
               ? { ...existing, ...value }
               : value;
      });
   }
   if (field) {
      const existing = scale[channel];
      scale[channel] = {
         ...(isScaleConfigRecord(existing) ? existing : {}),
         formatter: createNumberFormatter(format, fieldValues(data, field))
      };
   }
   return scale;
}

function valueTooltipItems(...fields: (string | undefined)[]) {
   return fields
      .filter((field): field is string => !!field)
      .map((field) => ({ field, valueFormatter: formatValue }));
}

/**
 * G2 axis ticks are formatted by `axis.<channel>.labelFormatter`; the scale
 * `formatter` option is not consulted for axis labels in G2 5.x.
 */
function createNumberAxis(
   channel: string,
   field: string | undefined,
   format: NumberFormat | undefined,
   data: unknown
) {
   if (!field) return {};
   return {
      [channel]: {
         labelFormatter: createNumberFormatter(format, fieldValues(data, field))
      }
   };
}

function isScaleConfigRecord(value: unknown): value is Record<string, unknown> {
   return typeof value === "object" && value !== null && !Array.isArray(value);
}

/**
 * Base conversion for common chart properties
 */
function convertBaseConfig(config: ChartConfig) {
   return {
      height: config.height,
      data: config.data || [], // Use the provided data or empty array as fallback
      title: config.title, // Include chart title in Ant Design Charts config
      colorPalette: config.colorPalette // Include color palette for theme application
      // Note: external data wiring is Kontext-specific and not passed to Ant Design Charts
   };
}

/**
 * Convert line chart config to Ant Design Charts LineOptions
 */
export function convertLineChartConfig(config: LineChartConfig) {
   const data = getChartAggregatedData(config, config.data || []);

   return {
      ...convertBaseConfig(config),
      data,
      xField: config.xField,
      yField: config.yField,
      colorField: config.colorField,
      connectNulls: config.connectNulls,
      scale: createNumberScale(
         [{ channel: "y", field: config.yField }],
         config.numberFormat,
         data
      ),
      axis: createNumberAxis("y", config.yField, config.numberFormat, data),
      tooltip: { items: valueTooltipItems(config.yField) }
   };
}

/**
 * Convert pie chart config to Ant Design Charts PieOptions
 */
export function convertPieChartConfig(config: PieChartConfig) {
   const data = getChartAggregatedData(config, config.data || []);

   return {
      ...convertBaseConfig(config),
      padding: "auto",
      data,
      angleField: config.angleField,
      colorField: config.colorField,
      scale: createNumberScale(
         [{ channel: "y", field: config.angleField }],
         config.numberFormat,
         data
      ),
      tooltip: { items: valueTooltipItems(config.angleField) }
   };
}

/**
 * Convert bar chart config to Ant Design Charts BarOptions
 */
export function convertBarChartConfig(config: BarChartConfig) {
   const data = getChartAggregatedData(config, config.data || []);

   return {
      ...convertBaseConfig(config),
      data,
      xField: config.xField,
      yField: config.yField,
      colorField: config.colorField,
      stack: config.stack,
      group: config.group,
      scale: createNumberScale(
         [{ channel: "y", field: config.yField }],
         config.numberFormat,
         data
      ),
      axis: createNumberAxis("y", config.yField, config.numberFormat, data),
      tooltip: { items: valueTooltipItems(config.yField) }
   };
}

/**
 * Convert column chart config to Ant Design Charts ColumnOptions
 */
export function convertColumnChartConfig(config: ColumnChartConfig) {
   const data = getChartAggregatedData(config, config.data || []);

   return {
      ...convertBaseConfig(config),
      data,
      xField: config.xField,
      yField: config.yField,
      colorField: config.colorField,
      stack: config.stack,
      group: config.group,
      scale: createNumberScale(
         [{ channel: "y", field: config.yField }],
         config.numberFormat,
         data
      ),
      axis: createNumberAxis("y", config.yField, config.numberFormat, data),
      tooltip: { items: valueTooltipItems(config.yField) }
   };
}

/**
 * Convert area chart config to Ant Design Charts AreaOptions
 */
export function convertAreaChartConfig(config: AreaChartConfig) {
   const data = getChartAggregatedData(config, config.data || []);

   return {
      ...convertBaseConfig(config),
      data,
      xField: config.xField,
      yField: config.yField,
      colorField: config.colorField,
      stack: config.stack,
      scale: createNumberScale(
         [{ channel: "y", field: config.yField }],
         config.numberFormat,
         data
      ),
      axis: createNumberAxis("y", config.yField, config.numberFormat, data),
      tooltip: { items: valueTooltipItems(config.yField) }
   };
}

/**
 * Convert scatter chart config to Ant Design Charts ScatterOptions
 */
export function convertScatterChartConfig(config: ScatterChartConfig) {
   const format = config.numberFormat;
   const data = config.data || [];
   return {
      ...convertBaseConfig(config),
      xField: config.xField,
      yField: config.yField,
      sizeField: config.sizeField,
      colorField: config.colorField,
      scale: createNumberScale(
         [
            { channel: "x", field: config.xField },
            { channel: "y", field: config.yField },
            { channel: "size", field: config.sizeField }
         ],
         format,
         data
      ),
      axis: {
         ...createNumberAxis("x", config.xField, format, data),
         ...createNumberAxis("y", config.yField, format, data)
      },
      tooltip: {
         items: valueTooltipItems(config.xField, config.yField)
      }
   };
}

/**
 * Convert dual axes chart config to Ant Design Charts DualAxesOptions
 * Converts flattened structure back to children array format
 */
export function convertDualAxesChartConfig(config: DualAxesChartConfig) {
   const baseConfig = convertBaseConfig(config);
   const format = config.numberFormat;
   const rawData = config.data || [];

   const leftData =
      config.leftAggregate && config.leftAggregate !== "none"
         ? aggregateData(rawData, {
              dimensionFields: [config.xField, config.leftColorField].filter(
                 (f): f is string => !!f
              ),
              metricFields: [config.leftYField],
              aggregationFunction: config.leftAggregate
           }).data
         : config.data;
   const rightData =
      config.rightAggregate && config.rightAggregate !== "none"
         ? aggregateData(rawData, {
              dimensionFields: [config.xField, config.rightColorField].filter(
                 (f): f is string => !!f
              ),
              metricFields: [config.rightYField],
              aggregationFunction: config.rightAggregate
           }).data
         : config.data;

   const leftFormatter = createNumberFormatter(
      format,
      fieldValues(leftData ?? rawData, config.leftYField)
   );
   const rightFormatter = createNumberFormatter(
      format,
      fieldValues(rightData ?? rawData, config.rightYField)
   );

   // Create children array from flattened structure
   const children = [
      // Left axis (typically bar/column)
      {
         data: leftData,
         type: (config.leftChartType || "Interval").toLowerCase(),
         xField: config.xField,
         yField: config.leftYField,
         ...(config.leftColorField
            ? { colorField: config.leftColorField }
            : {}),
         // Only add stack for interval and area chart types
         ...(config.leftStack &&
         (config.leftChartType === "interval" ||
            config.leftChartType === "area")
            ? { stack: config.leftStack }
            : {}),
         axis: {
            y: {
               labelFormatter: leftFormatter
            }
         },
         scale: { y: { formatter: leftFormatter } },
         tooltip: { items: valueTooltipItems(config.leftYField) }
      },
      // Right axis (typically line)
      {
         data: rightData,
         type: (config.rightChartType || "line").toLowerCase(),
         xField: config.xField,
         yField: config.rightYField,
         ...(config.rightColorField
            ? { colorField: config.rightColorField }
            : {}),
         // Only add stack for interval and area chart types
         ...(config.rightStack &&
         (config.rightChartType === "interval" ||
            config.rightChartType === "area")
            ? { stack: config.rightStack }
            : {}),
         axis: {
            y: {
               position: "right",
               labelFormatter: rightFormatter
            }
         },
         scale: { y: { formatter: rightFormatter } },
         tooltip: { items: valueTooltipItems(config.rightYField) }
      }
   ].filter((child) => child.yField); // Only include children with valid yField

   return {
      ...baseConfig,
      xField: config.xField,
      children
   };
}

/**
 * Convert funnel chart config to Ant Design Charts FunnelOptions
 */
export function convertFunnelChartConfig(config: FunnelChartConfig) {
   const data = config.data || [];
   return {
      ...convertBaseConfig(config),
      xField: config.xField,
      yField: config.yField,
      ...(config.compareField ? { compareField: config.compareField } : {}),
      ...(config.seriesField ? { seriesField: config.seriesField } : {}),
      ...(config.isTransposed !== undefined
         ? { isTransposed: config.isTransposed }
         : {}),
      scale: createNumberScale(
         [{ channel: "y", field: config.yField }],
         config.numberFormat,
         data
      ),
      label: {
         ...(config.label ?? {}),
         formatter: (text: unknown) =>
            formatValue(text as number | string | null | undefined)
      },
      tooltip: {
         title: false,
         items: [
            (datum: Record<string, unknown>) => ({
               name: String(datum[config.xField] ?? ""),
               value: formatValue(
                  datum[config.yField] as number | string | null | undefined
               )
            })
         ]
      }
   };
}

/**
 * Convert heat map chart config to Ant Design Charts HeatmapOptions
 */
export function convertHeatMapChartConfig(config: HeatMapConfig) {
   const format = config.numberFormat;
   const data = config.data || [];
   const metricField = config.colorField ?? config.sizeField;
   return {
      ...convertBaseConfig(config),
      xField: config.xField,
      yField: config.yField,
      colorField: config.colorField,
      sizeField: config.sizeField,
      ...(config.shapeField ? { shapeField: config.shapeField } : {}),
      ...(config.label ? { label: config.label } : {}),
      ...(config.mark ? { mark: config.mark } : {}),
      ...(metricField
         ? {
              tooltip: {
                 title: {
                    field: metricField,
                    valueFormatter: formatValue
                 }
              }
           }
         : {}),
      scale: createNumberScale(
         [
            { channel: "color", field: config.colorField },
            { channel: "size", field: config.sizeField }
         ],
         format,
         data
      )
   };
}

/**
 * Convert histogram chart config to Ant Design Charts HistogramOptions
 */
export function convertHistogramChartConfig(config: HistogramChartConfig) {
   const data = config.data || [];
   return {
      ...convertBaseConfig(config),
      data,
      binField: config.binField,
      colorField: config.colorField,
      binWidth: config.binWidth,
      binNumber: config.binNumber,
      channel: config.channel,
      stack: config.stack,
      style: config.style,
      scale: createNumberScale(
         [{ channel: "x", field: config.binField }],
         config.numberFormat,
         data
      ),
      axis: createNumberAxis("x", config.binField, config.numberFormat, data)
   };
}

/**
 * Convert box chart config to Ant Design Charts BoxOptions
 */
export function convertBoxChartConfig(config: BoxChartConfig) {
   const data = config.data || [];
   return {
      ...convertBaseConfig(config),
      data,
      xField: config.xField,
      yField: config.yField,
      colorField: config.colorField,
      boxType: config.boxType,
      legend: config.legend,
      style: config.style,
      scale: mergeUserScale(
         "y",
         config.yField,
         config.numberFormat,
         data,
         config.scale
      ),
      axis: createNumberAxis("y", config.yField, config.numberFormat, data),
      tooltip: {
         items: [
            { name: "min", channel: "y", valueFormatter: formatValue },
            { name: "q1", channel: "y1", valueFormatter: formatValue },
            { name: "q2", channel: "y2", valueFormatter: formatValue },
            { name: "q3", channel: "y3", valueFormatter: formatValue },
            { name: "max", channel: "y4", valueFormatter: formatValue }
         ]
      }
   };
}

/**
 * Convert radar chart config to Ant Design Charts RadarOptions
 */
export function convertRadarChartConfig(config: RadarChartConfig) {
   // `@ant-design/plots` currently throws for `coordinateType: "radar"`
   // (`Missing encode for position channel`), so we render through the
   // compatible polar path until the upstream radar coordinate is stable.
   const coordinateType =
      config.coordinateType === "radar"
         ? "polar"
         : (config.coordinateType ?? "polar");

   const data = config.data || [];
   const userAxis = isScaleConfigRecord(config.axis) ? config.axis : {};
   const userYAxis = isScaleConfigRecord(userAxis.y) ? userAxis.y : {};
   const yFormatter = createNumberFormatter(
      config.numberFormat,
      fieldValues(data, config.yField)
   );

   return {
      ...convertBaseConfig(config),
      data,
      xField: config.xField,
      yField: config.yField,
      colorField: config.colorField,
      coordinateType,
      axis: {
         ...userAxis,
         y: {
            ...userYAxis,
            labelFormatter:
               typeof userYAxis.labelFormatter === "function"
                  ? userYAxis.labelFormatter
                  : yFormatter
         }
      },
      area: config.area,
      point: config.point,
      style: config.style,
      scale: mergeUserScale(
         "y",
         config.yField,
         config.numberFormat,
         data,
         config.scale
      ),
      tooltip: { items: valueTooltipItems(config.yField) }
   };
}

/**
 * Main converter function that routes to appropriate converter based on chart type
 */
export function convertChartConfig(config: ChartConfig): unknown {
   switch (config.chartType) {
      case "line":
         return convertLineChartConfig(config as LineChartConfig);
      case "pie":
         return convertPieChartConfig(config as PieChartConfig);
      case "bar":
         return convertBarChartConfig(config as BarChartConfig);
      case "column":
         return convertColumnChartConfig(config as ColumnChartConfig);
      case "area":
         return convertAreaChartConfig(config as AreaChartConfig);
      case "scatter":
         return convertScatterChartConfig(config as ScatterChartConfig);
      case "dualAxes":
         return convertDualAxesChartConfig(config as DualAxesChartConfig);
      case "funnel":
         return convertFunnelChartConfig(config as FunnelChartConfig);
      case "heatmap":
         return convertHeatMapChartConfig(config as HeatMapConfig);
      case "histogram":
         return convertHistogramChartConfig(config as HistogramChartConfig);
      case "box":
         return convertBoxChartConfig(config as BoxChartConfig);
      case "radar":
         return convertRadarChartConfig(config as RadarChartConfig);
      case "map":
         // The map adapter consumes the Kontext config directly (no AntV
         // conversion); pass the whole config through as render props so
         // ChartFactory's data/empty checks keep working.
         return { ...config };
      default:
         throw new Error(`Unsupported chart type.`);
   }
}
