import { z } from "zod";
import { BaseChartConfigSchema } from "./base";

/**
 * Map data ships Australia only; see docs/development/map-data.md for the
 * source policy.
 */
export const MapSourceSchema = z
   .enum(["au"])
   .describe("Topology source bundle ('au' = ABS ASGS)");

export const MapLevelSchema = z
   .enum(["ste", "sa4", "sa3", "lga"])
   .describe(
      "AU topology admin level: 'ste' (states/territories), 'sa4', 'sa3', or 'lga'"
   );

export const mapChartSchema = BaseChartConfigSchema.extend({
   chartType: z.literal("map"),
   sourceCode: MapSourceSchema,
   levelCode: MapLevelSchema,
   regionIdField: z
      .string()
      .describe(
         "Data column whose values join to the topology feature kv_id (ABS region codes/ids)"
      ),
   valueField: z
      .string()
      .describe("Numeric data column that drives the choropleth color scale")
}).describe(
   "Choropleth map chart config (flat object, chartType: 'map'). Required: title, height, sourceCode (always 'au'), levelCode ('ste'/'sa4'/'sa3'/'lga'), regionIdField, valueField. regionIdField joins data rows to geographic features by kv_id; valueField colors regions. Data must be TabularData rows with exactly one row per region id."
);

export type MapChartConfig = z.infer<typeof mapChartSchema>;
