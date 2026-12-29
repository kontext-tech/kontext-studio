import { useTranslation } from "@kontext-tech/i18n";
import { Alert, Spin, theme } from "antd";
import React, { useEffect, useMemo, useState } from "react";
import type { TabularData } from "@kontext-tech/schema";
import { useTheme } from "@kontext-tech/theme";
import type { MapChartConfig } from "../types/chart";
import { Legend } from "./map/Legend";
import { ProjectionEngine } from "./map/ProjectionEngine";
import { createChoroplethScale } from "./map/scales";
import type { KontextFeature, SourceCode } from "./map/topology";
import {
   buildMetricRows,
   loadTopologyFeatures,
   MapLevelUnavailableError,
   NoMapDataReleaseError
} from "./map/topologyLoader";
import { MAP_VIEWPORT } from "./map/projections";
import { ensureMapChartStyles } from "./map/mapChartStyles";

/**
 * Props MapChart receives from ChartFactory's render injection
 * (`...themedConfig`, which spreads the converted map config).
 */
export interface MapChartProps {
   config?: Partial<MapChartConfig>;
   sourceCode?: SourceCode;
   levelCode?: Partial<MapChartConfig>["levelCode"];
   regionIdField?: string;
   valueField?: string;
   colorPalette?: MapChartConfig["colorPalette"];
   numberFormat?: MapChartConfig["numberFormat"];
   data?: TabularData;
   height?: number;
   /**Injected by ChartFactory for AntV instances; the map has no plot instance. */ onReady?: (
      plot: unknown
   ) => void;
}

export const MapChart: React.FC<MapChartProps> = ({
   sourceCode,
   levelCode,
   regionIdField,
   valueField,
   colorPalette,
   numberFormat,
   data,
   height,
   onReady: _onReady
}) => {
   const { token } = theme.useToken();
   const { t } = useTranslation("chart");
   const { isDarkMode } = useTheme();
   const requestKey =
      sourceCode && levelCode ? `${sourceCode}:${levelCode}` : null;
   const [loaded, setLoaded] = useState<{
      key: string;
      features: KontextFeature[] | null;
      error: {
         message: string;
         kind: "missingRelease" | "levelMissing" | "error";
      } | null;
   } | null>(null);

   ensureMapChartStyles();

   useEffect(() => {
      let cancelled = false;
      if (!sourceCode || !levelCode || !requestKey) {
         return undefined;
      }
      loadTopologyFeatures(sourceCode, levelCode)
         .then((resolvedFeatures) => {
            if (!cancelled) {
               setLoaded({
                  key: requestKey,
                  features: resolvedFeatures,
                  error: null
               });
            }
         })
         .catch((loadError: unknown) => {
            if (!cancelled) {
               const kind =
                  loadError instanceof NoMapDataReleaseError
                     ? ("missingRelease" as const)
                     : loadError instanceof MapLevelUnavailableError
                       ? ("levelMissing" as const)
                       : ("error" as const);
               setLoaded({
                  key: requestKey,
                  features: null,
                  error: {
                     kind,
                     message:
                        loadError instanceof Error
                           ? loadError.message
                           : String(loadError)
                  }
               });
            }
         });
      return () => {
         cancelled = true;
      };
   }, [requestKey, sourceCode, levelCode]);

   const current = loaded?.key === requestKey ? loaded : null;
   const features = current?.features ?? null;
   const loadError = current?.error ?? null;

   const metricRows = useMemo(() => {
      if (!data || !regionIdField || !valueField) {
         return [];
      }
      return buildMetricRows(data, regionIdField, valueField);
   }, [data, regionIdField, valueField]);

   const scale = useMemo(
      () =>
         createChoroplethScale(
            metricRows,
            isDarkMode ? "dark" : "light",
            colorPalette ?? "kontext",
            numberFormat ?? "short"
         ),
      [metricRows, isDarkMode, colorPalette, numberFormat]
   );

   if (loadError) {
      const title =
         loadError.kind === "levelMissing"
            ? t("map.levelNotInDataTitle", { level: levelCode })
            : t("map.dataUnavailableTitle");
      const description =
         loadError.kind === "levelMissing"
            ? t("map.levelMissingDescription")
            : loadError.kind === "missingRelease"
              ? t("map.missingReleaseDescription")
              : loadError.message;
      return (
         <Alert
            type={loadError.kind === "error" ? "error" : "warning"}
            showIcon
            title={title}
            description={description}
         />
      );
   }

   if (!features) {
      return (
         <div style={{ display: "grid", placeItems: "center", height: 300 }}>
            <Spin />
         </div>
      );
   }

   const mapVars = {
      "--kontext-map-sea": token.colorBgContainer,
      "--kontext-map-stroke": token.colorBorder,
      // AntV plots draw on the card background with no visible frame or sea
      // tint, and their hairlines are a faint neutral — match that here.
      "--kontext-map-region-stroke": `color-mix(in srgb, ${token.colorBorder} 32%, transparent)`,
      "--kontext-map-label": token.colorTextSecondary
   } as React.CSSProperties;

   // The map keeps its aspect; honor the configured height by bounding the
   // rendered width (viewBox 960x640 -> height * 1.5).
   const maxWidth = Math.min(
      MAP_VIEWPORT.width,
      Math.round((height ?? MAP_VIEWPORT.height) * 1.5)
   );

   return (
      <div style={{ ...mapVars, width: "100%" }}>
         <div style={{ width: "100%", maxWidth }}>
            <ProjectionEngine
               source={sourceCode ?? "au"}
               features={features}
               fillFor={scale.fillFor}
               activeRegionId={null}
               canDrillDown={false}
               onSelectRegion={() => undefined}
            />
            <Legend legend={scale.legend} />
         </div>
      </div>
   );
};
