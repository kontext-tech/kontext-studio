// Vendored from kontext-viz packages/kontext-map/src/lib/projections.ts @ 8604fd5.
// World uses the UN-endorsed Equal Earth projection (equal-area, not
// Europe-centered) instead of Mercator.
import { geoAlbers, geoEqualEarth, geoPath } from "d3";
import type { FeatureCollection, Geometry } from "geojson";

import type { FeatureProperties, SourceCode } from "./topology";

export const MAP_VIEWPORT = {
   width: 960,
   height: 640
} as const;

export function createProjectionPath(
   source: SourceCode,
   featureCollection: FeatureCollection<Geometry, FeatureProperties>
) {
   const projection =
      source === "au"
         ? geoAlbers().rotate([-132, 0]).center([0, -26]).parallels([-18, -36])
         : geoEqualEarth();

   projection.fitSize(
      [MAP_VIEWPORT.width, MAP_VIEWPORT.height],
      featureCollection as never
   );
   return geoPath(projection);
}
