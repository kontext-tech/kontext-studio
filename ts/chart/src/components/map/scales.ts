// Vendored from kontext-viz packages/kontext-map/src/lib/scales.ts @ 8604fd5,
// then adapted in kontext-studio: quantized bins became a continuous
// sequential ramp (theme- and palette-aware) with a gradient legend.
import * as d3 from "d3";
import type { NumberFormat } from "@kontext-tech/schema";
import { createNumberFormatter } from "../../utils/formatUtils";

export interface MetricRow {
   kv_id: string;
   value: number;
}

export interface ContinuousLegend {
   minLabel: string;
   maxLabel: string;
   stops: string[];
}

export interface ChoroplethScale {
   fillFor: (kvId: string) => string;
   legend: ContinuousLegend | null;
   hasData: boolean;
}

const EMPTY_FILL = "rgba(255, 255, 255, 0.08)";
const STOP_COUNT = 5;

type ColorInterpolator = (t: number) => string;

const RAMPS: Record<"light" | "dark", [string, string]> = {
   // Single-hue blue ramps anchored to the app brand: less = lighter,
   // more = deeper (light theme) / brighter (dark theme).
   light: ["#dbeaf7", "#0e3e63"],
   dark: ["#2c3f50", "#9adcf5"]
};

/** Resolve a d3 interpolator matching the palette name (e.g. "viridis"). */
function paletteInterpolator(palette: string): ColorInterpolator | null {
   if (palette === "kontext") {
      return null;
   }
   const d3any = d3 as unknown as Record<string, unknown>;
   const key = `interpolate${palette[0].toUpperCase()}${palette.slice(1)}`;
   const candidate = d3any[key];
   if (typeof candidate === "function") {
      return candidate as ColorInterpolator;
   }
   return null;
}

export function createChoroplethScale(
   rows: MetricRow[],
   theme: "light" | "dark" = "light",
   palette = "kontext",
   numberFormat: NumberFormat = "short"
): ChoroplethScale {
   if (rows.length === 0) {
      return { fillFor: () => EMPTY_FILL, legend: null, hasData: false };
   }

   const values = rows.map((row) => row.value);
   const minValue = Math.min(...values);
   const maxValue = Math.max(...values);
   const domain = [minValue, minValue === maxValue ? maxValue + 1 : maxValue];
   const interpolator = paletteInterpolator(palette);
   const scale = interpolator
      ? (d3
           .scaleSequential(interpolator)
           .domain(domain)
           .clamp(true) as unknown as (value: number) => string)
      : (d3
           .scaleLinear<string>()
           .domain(domain)
           .range(RAMPS[theme])
           .interpolate(d3.interpolateRgb)
           .clamp(true) as unknown as (value: number) => string);
   const byId = new Map(rows.map((row) => [row.kv_id, row.value]));

   const stops = Array.from({ length: STOP_COUNT }, (_, index) =>
      scale(minValue + ((maxValue - minValue) * index) / (STOP_COUNT - 1))
   );
   const formatLegendValue = createNumberFormatter(numberFormat, [
      minValue,
      maxValue
   ]);

   return {
      fillFor(kvId: string) {
         const value = byId.get(kvId);
         if (value === undefined) {
            return EMPTY_FILL;
         }
         return scale(value);
      },
      legend: {
         minLabel: formatLegendValue(minValue),
         maxLabel: formatLegendValue(maxValue),
         stops
      },
      hasData: true
   };
}
