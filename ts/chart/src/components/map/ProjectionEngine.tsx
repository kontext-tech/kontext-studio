// Vendored from kontext-viz packages/kontext-map/src/components/ProjectionEngine.tsx @ 8604fd5.
// CSS classes renamed to the kontext-map-* namespace for studio.
// Adds pan/zoom (d3-zoom wheel + drag, plus +/-/reset buttons).
import { useTranslation } from "@kontext-tech/i18n";
import { select, zoom, zoomIdentity, type ZoomBehavior } from "d3";
import type { FeatureCollection, Geometry } from "geojson";
import { useEffect, useMemo, useRef, useState } from "react";

import { createProjectionPath, MAP_VIEWPORT } from "./projections";
import type { KontextFeature, SourceCode } from "./topology";
import { getFeatureProperties } from "./topology";
import { MapPath } from "./MapPath";

interface LabelPlacement {
   kvId: string;
   name: string;
   x: number;
   y: number;
}

interface LabelBox {
   left: number;
   right: number;
   top: number;
   bottom: number;
}

const LABEL_FONT_SIZE = 12;
const LABEL_PADDING_X = 10;
const LABEL_PADDING_Y = 6;
const LABEL_CHAR_WIDTH = 7;
const MIN_LABEL_AREA = 1400;
const MIN_LABEL_HEIGHT = 18;

function overlaps(a: LabelBox, b: LabelBox): boolean {
   return (
      a.left < b.right &&
      a.right > b.left &&
      a.top < b.bottom &&
      a.bottom > b.top
   );
}

function buildVisibleLabels(
   features: KontextFeature[],
   path: ReturnType<typeof createProjectionPath>
) {
   const acceptedBoxes: LabelBox[] = [];
   const labelCandidates = features
      .map((feature) => {
         const properties = getFeatureProperties(feature);
         const [x, y] = path.centroid(feature as never);
         const [[minX, minY], [maxX, maxY]] = path.bounds(feature as never);
         const width = Math.max(0, maxX - minX);
         const height = Math.max(0, maxY - minY);
         const area = path.area(feature as never);
         const labelWidth =
            properties.kv_name.length * LABEL_CHAR_WIDTH + LABEL_PADDING_X * 2;
         const labelHeight = LABEL_FONT_SIZE + LABEL_PADDING_Y * 2;

         if (!Number.isFinite(x) || !Number.isFinite(y)) {
            return null;
         }

         if (
            area < MIN_LABEL_AREA ||
            height < MIN_LABEL_HEIGHT ||
            width < labelWidth
         ) {
            return null;
         }

         const box = {
            left: x - labelWidth / 2,
            right: x + labelWidth / 2,
            top: y - labelHeight / 2,
            bottom: y + labelHeight / 2
         };

         if (
            box.left < minX ||
            box.right > maxX ||
            box.top < minY ||
            box.bottom > maxY
         ) {
            return null;
         }

         return {
            placement: {
               kvId: properties.kv_id,
               name: properties.kv_name,
               x,
               y
            },
            area,
            box
         };
      })
      .filter(
         (
            candidate
         ): candidate is {
            placement: LabelPlacement;
            area: number;
            box: LabelBox;
         } => candidate !== null
      )
      .sort((left, right) => right.area - left.area);

   return labelCandidates.reduce<LabelPlacement[]>((placements, candidate) => {
      if (acceptedBoxes.some((accepted) => overlaps(accepted, candidate.box))) {
         return placements;
      }

      acceptedBoxes.push(candidate.box);
      placements.push(candidate.placement);
      return placements;
   }, []);
}

interface ProjectionEngineProps {
   source: SourceCode;
   features: KontextFeature[];
   fillFor: (kvId: string) => string;
   activeRegionId: string | null;
   canDrillDown: boolean;
   onSelectRegion: (feature: KontextFeature) => void;
}

const ZOOM_STEP = 1.5;

export function ProjectionEngine({
   source,
   features,
   fillFor,
   activeRegionId,
   canDrillDown,
   onSelectRegion
}: ProjectionEngineProps) {
   const { t } = useTranslation("chart");
   const svgRef = useRef<SVGSVGElement | null>(null);
   const zoomRef = useRef<ZoomBehavior<SVGSVGElement, unknown> | null>(null);
   const [gTransform, setGTransform] = useState<string | null>(null);

   useEffect(() => {
      const svgElement = svgRef.current;
      if (!svgElement) {
         return undefined;
      }

      const behavior = zoom<SVGSVGElement, unknown>().scaleExtent([1, 12]);
      zoomRef.current = behavior;
      const selection = select(svgElement).call(behavior);
      behavior.on("zoom", (event) => {
         // React owns the transform attribute so chart-embed re-renders
         // (notebook blocks) cannot drop the applied zoom.
         setGTransform(event.transform.toString());
      });
      return () => {
         behavior.on("zoom", null);
         selection.on(".zoom", null);
      };
   }, []);

   // Zoom re-renders only touch the <g> transform: keep projection, path and
   // label placement out of that path via useMemo.
   const geometry = useMemo(() => {
      const featureCollection: FeatureCollection<Geometry> = {
         type: "FeatureCollection",
         features
      };
      const path = createProjectionPath(source, featureCollection as never);
      const paths = features.map((feature) => path(feature as never));
      const labels = buildVisibleLabels(features, path);
      return { paths, labels };
   }, [source, features]);

   if (features.length === 0) {
      return (
         <div className="kontext-map-status kontext-map-empty">
            {t("map.noFeatures")}
         </div>
      );
   }

   const runZoomTransform = (
      callback: (
         behavior: ZoomBehavior<SVGSVGElement, unknown>,
         svg: SVGSVGElement
      ) => void
   ) => {
      const svg = svgRef.current;
      const behavior = zoomRef.current;
      if (svg && behavior) {
         callback(behavior, svg);
      }
   };

   return (
      <div className="kontext-map-canvas">
         <svg
            ref={svgRef}
            className="kontext-map-svg"
            viewBox={`0 0 ${MAP_VIEWPORT.width} ${MAP_VIEWPORT.height}`}
            aria-label={t("map.zoomableMapAria")}
         >
            <rect
               width={MAP_VIEWPORT.width}
               height={MAP_VIEWPORT.height}
               fill="var(--kontext-map-sea)"
            />
            <g
               className={`kontext-map-viewport${
                  features.length > 160 ? " is-dense" : ""
               }`}
               transform={gTransform ?? undefined}
            >
               {features.map((feature, index) => {
                  const properties = getFeatureProperties(feature);
                  const pathData = geometry.paths[index];
                  if (!pathData) {
                     return null;
                  }

                  return (
                     <MapPath
                        key={properties.kv_id}
                        feature={feature}
                        fill={fillFor(properties.kv_id)}
                        isActive={activeRegionId === properties.kv_id}
                        isInteractive={canDrillDown}
                        pathData={pathData}
                        onSelectRegion={onSelectRegion}
                     />
                  );
               })}
               <g aria-hidden="true" className="kontext-map-label-layer">
                  {geometry.labels.map((label) => (
                     <text
                        key={label.kvId}
                        className="kontext-map-label"
                        textAnchor="middle"
                        x={label.x}
                        y={label.y}
                     >
                        {label.name}
                     </text>
                  ))}
               </g>
            </g>
         </svg>
         <div
            className="kontext-map-zoom"
            aria-label={t("map.zoomControlsAria")}
         >
            <button
               type="button"
               aria-label={t("map.zoomIn")}
               onClick={() => {
                  runZoomTransform((behavior, svg) => {
                     select(svg)
                        .transition()
                        .duration(150)
                        .call(behavior.scaleBy, ZOOM_STEP);
                  });
               }}
            >
               +
            </button>
            <button
               type="button"
               aria-label={t("map.zoomOut")}
               onClick={() => {
                  runZoomTransform((behavior, svg) => {
                     select(svg)
                        .transition()
                        .duration(150)
                        .call(behavior.scaleBy, 1 / ZOOM_STEP);
                  });
               }}
            >
               −
            </button>
            <button
               type="button"
               aria-label={t("map.resetZoom")}
               onClick={() => {
                  runZoomTransform((behavior, svg) => {
                     select(svg)
                        .transition()
                        .duration(150)
                        .call(behavior.transform, zoomIdentity);
                  });
               }}
            >
               ⤾
            </button>
         </div>
      </div>
   );
}
