/**
 * Chart configuration converters
 * Utilities to convert Kontext chart configs to Ant Design Charts format
 */

import type {
   AreaChartConfig,
   BarChartConfig,
   BoxChartConfig,
   ChartConfig,
   ChartStackConfig,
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
import {
   createNumberFormatter,
   formatNumber,
   formatValue
} from "../utils/formatUtils";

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
 * Return actual numeric values, or null when the field contains any
 * non-numeric (e.g. coded string or date) value.
 */
function numericFieldValues(data: unknown, field: string): number[] | null {
   if (!Array.isArray(data)) return null;
   const values: number[] = [];
   for (const row of data) {
      if (!row || typeof row !== "object") continue;
      const raw = (row as Record<string, unknown>)[field];
      if (raw === null || raw === undefined || raw === "") continue;
      if (typeof raw !== "number" || !Number.isFinite(raw)) return null;
      values.push(raw);
   }
   return values;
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
      const existing = isScaleConfigRecord(scale[channel])
         ? scale[channel]
         : {};
      scale[channel] = {
         ...existing,
         formatter:
            existing.formatter === undefined || existing.formatter === null
               ? createNumberFormatter(format, fieldValues(data, field))
               : existing.formatter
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
 * G2 stacks series in the row order encountered within each x category.
 * Data ordered per-category (for example by value) therefore stacks each
 * group in a different series order. Sort the stack by the series' global
 * first-seen order so every group matches the legend and color scale.
 */
function withConsistentStackOrder(
   stack: ChartStackConfig | undefined,
   seriesField: string | undefined,
   data: unknown
): ChartStackConfig | undefined {
   if (!stack || !seriesField || !Array.isArray(data)) return stack;

   const seriesRank = new Map<unknown, number>();
   for (const row of data) {
      if (!row || typeof row !== "object") continue;
      const value = (row as Record<string, unknown>)[seriesField];
      if (!seriesRank.has(value)) {
         seriesRank.set(value, seriesRank.size);
      }
   }
   if (seriesRank.size <= 1) return stack;

   const orderBy = (datum: Record<string, unknown>) =>
      seriesRank.get(datum?.[seriesField]) ?? Number.MAX_SAFE_INTEGER;

   if (stack === true) return { orderBy };
   if (typeof stack === "object" && stack !== null && !Array.isArray(stack)) {
      return stack.orderBy === undefined ? { ...stack, orderBy } : stack;
   }
   return stack;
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
 * Shared conversion for single-axis Cartesian charts (line, bar, column, area).
 */
function convertCartesianChartConfig(
   config:
      LineChartConfig | BarChartConfig | ColumnChartConfig | AreaChartConfig,
   extras: Record<string, unknown> = {}
) {
   const data = getChartAggregatedData(config, config.data || []);
   const normalizedExtras = { ...extras };
   if ("stack" in normalizedExtras) {
      normalizedExtras.stack = withConsistentStackOrder(
         normalizedExtras.stack as ChartStackConfig | undefined,
         config.colorField,
         data
      );
   }

   return {
      ...convertBaseConfig(config),
      data,
      xField: config.xField,
      yField: config.yField,
      colorField: config.colorField,
      ...normalizedExtras,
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
function convertPieChartConfig(config: PieChartConfig) {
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

function convertLineChartConfig(config: LineChartConfig) {
   return convertCartesianChartConfig(config, {
      connectNulls: config.connectNulls
   });
}

function convertBarChartConfig(config: BarChartConfig) {
   return convertCartesianChartConfig(config, {
      stack: config.stack,
      group: config.group
   });
}

function convertColumnChartConfig(config: ColumnChartConfig) {
   return convertCartesianChartConfig(config, {
      stack: config.stack,
      group: config.group
   });
}

function convertAreaChartConfig(config: AreaChartConfig) {
   return convertCartesianChartConfig(config, { stack: config.stack });
}

/**
 * Convert scatter chart config to Ant Design Charts ScatterOptions
 */
function convertScatterChartConfig(config: ScatterChartConfig) {
   const format = config.numberFormat;
   const data = config.data || [];
   const xValues = numericFieldValues(data, config.xField);
   return {
      ...convertBaseConfig(config),
      xField: config.xField,
      yField: config.yField,
      sizeField: config.sizeField,
      colorField: config.colorField,
      scale: {
         ...(xValues !== null
            ? { x: { formatter: createNumberFormatter(format, xValues) } }
            : {}),
         ...createNumberScale(
            [
               { channel: "y", field: config.yField },
               { channel: "size", field: config.sizeField }
            ],
            format,
            data
         )
      },
      axis: {
         ...(xValues !== null
            ? {
                 x: {
                    labelFormatter: createNumberFormatter(format, xValues)
                 }
              }
            : {}),
         ...createNumberAxis("y", config.yField, format, data)
      },
      tooltip: {
         items: [
            ...(xValues !== null
               ? [{ field: config.xField, valueFormatter: formatValue }]
               : [{ field: config.xField }]),
            ...valueTooltipItems(config.yField)
         ]
      }
   };
}

/**
 * Convert dual axes chart config to Ant Design Charts DualAxesOptions
 * Converts flattened structure back to children array format
 */
function convertDualAxesChartConfig(config: DualAxesChartConfig) {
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
            ? {
                 stack: withConsistentStackOrder(
                    config.leftStack,
                    config.leftColorField,
                    leftData
                 )
              }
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
            ? {
                 stack: withConsistentStackOrder(
                    config.rightStack,
                    config.rightColorField,
                    rightData
                 )
              }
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
function convertFunnelChartConfig(config: FunnelChartConfig) {
   const data = config.data || [];
   const format = config.numberFormat;
   const userLabel = isScaleConfigRecord(config.label) ? config.label : {};
   const labelFormatter =
      typeof userLabel.formatter === "function"
         ? userLabel.formatter
         : (text: unknown) => {
              if (
                 format === "thousands" ||
                 format === "millions" ||
                 format === "billions"
              ) {
                 return formatNumber(
                    text as number | string | null | undefined,
                    format
                 );
              }
              return formatValue(text as number | string | null | undefined);
           };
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
         format,
         data
      ),
      label: {
         ...userLabel,
         formatter: labelFormatter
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
function convertHeatMapChartConfig(config: HeatMapConfig) {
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
function convertHistogramChartConfig(config: HistogramChartConfig) {
   const data = config.data || [];
   return {
      ...convertBaseConfig(config),
      data,
      binField: config.binField,
      colorField: config.colorField,
      binWidth: config.binWidth,
      binNumber: config.binNumber,
      channel: config.channel,
      stack: withConsistentStackOrder(config.stack, config.colorField, data),
      style: config.style,
      scale: createNumberScale(
         [{ channel: "x", field: config.binField }],
         config.numberFormat,
         data
      ),
      axis: {
         ...createNumberAxis("x", config.binField, config.numberFormat, data),
         y: {
            labelFormatter: (value: number | string) =>
               formatNumber(value, config.numberFormat)
         }
      }
   };
}

/**
 * Convert box chart config to Ant Design Charts BoxOptions
 */
function convertBoxChartConfig(config: BoxChartConfig) {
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
function convertRadarChartConfig(config: RadarChartConfig) {
   // `@ant-design/plots` currently throws for `coordinateType: "radar"`
   // (`Missing encode for position channel`), so we render through the
   // compatible polar path until the upstream radar coordinate is stable.
   const coordinateType =
      config.coordinateType === "radar"
         ? "polar"
         : (config.coordinateType ?? "polar");

   const data = config.data || [];
   const userAxis = isScaleConfigRecord(config.axis) ? config.axis : {};
   const yFormatter = createNumberFormatter(
      config.numberFormat,
      fieldValues(data, config.yField)
   );

   let yAxis: unknown;
   if (userAxis.y === false) {
      yAxis = false;
   } else if (isScaleConfigRecord(userAxis.y)) {
      const userFormatter = userAxis.y.labelFormatter;
      yAxis = {
         ...userAxis.y,
         labelFormatter:
            typeof userFormatter === "function" ||
            typeof userFormatter === "string"
               ? userFormatter
               : yFormatter
      };
   } else {
      yAxis = { labelFormatter: yFormatter };
   }

   return {
      ...convertBaseConfig(config),
      data,
      xField: config.xField,
      yField: config.yField,
      colorField: config.colorField,
      coordinateType,
      axis: {
         ...userAxis,
         y: yAxis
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
