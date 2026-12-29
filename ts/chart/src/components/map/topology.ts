// Vendored from kontext-viz packages/kontext-map/src/lib/topology.ts @ 8604fd5.
// Render core for the map chart type; d3 + topojson-client only.
import { translate } from "@kontext-tech/i18n";
import { feature } from "topojson-client";
import type {
   Feature,
   FeatureCollection,
   Geometry,
   MultiPolygon,
   Polygon,
   Position
} from "geojson";

export type SourceCode = "world" | "au";
export type LevelCode = "admin0" | "admin1" | "ste" | "sa4" | "sa3" | "lga";

export interface FeatureProperties {
   kv_id: string;
   kv_name: string;
   kv_parent_id: string | null;
}

export interface TopologyTransform {
   scale: [number, number];
   translate: [number, number];
}

export interface TopologyGeometry {
   type: string;
   arcs?: unknown;
   coordinates?: unknown;
   properties: FeatureProperties;
}

export interface TopologyObject {
   type: "GeometryCollection";
   geometries: TopologyGeometry[];
}

export interface KontextTopology {
   type: "Topology";
   bbox?: [number, number, number, number];
   transform?: TopologyTransform;
   objects: Record<string, TopologyObject>;
   arcs: number[][][];
}

export type KontextFeature = Feature<Geometry, FeatureProperties>;
export type KontextFeatureCollection = FeatureCollection<
   Geometry,
   FeatureProperties
>;

function signedRingArea(ring: Position[]): number {
   let area = 0;

   for (let index = 0; index < ring.length - 1; index += 1) {
      const [x1, y1] = ring[index];
      const [x2, y2] = ring[index + 1];
      area += x1 * y2 - x2 * y1;
   }

   return area / 2;
}

function normalizePolygonRings(rings: Position[][]): Position[][] {
   return rings.map((ring, index) => {
      const isExteriorRing = index === 0;
      const isClockwise = signedRingArea(ring) < 0;
      const shouldBeClockwise = isExteriorRing;

      return isClockwise === shouldBeClockwise ? ring : [...ring].reverse();
   });
}

function normalizeGeometryOrientation(geometry: Geometry): Geometry {
   if (geometry.type === "Polygon") {
      return {
         ...(geometry as Polygon),
         coordinates: normalizePolygonRings(geometry.coordinates)
      };
   }

   if (geometry.type === "MultiPolygon") {
      return {
         ...(geometry as MultiPolygon),
         coordinates: geometry.coordinates.map((polygon) =>
            normalizePolygonRings(polygon)
         )
      };
   }

   return geometry;
}

function normalizeFeatureOrientation(
   featureCandidate: KontextFeature
): KontextFeature {
   if (!featureCandidate.geometry) {
      return featureCandidate;
   }

   return {
      ...featureCandidate,
      geometry: normalizeGeometryOrientation(featureCandidate.geometry)
   };
}

export function getTopologyObjectName(topology: KontextTopology): string {
   const [objectName] = Object.keys(topology.objects);
   if (!objectName) {
      throw new Error(translate("chart", "map.topologyNoObjects"));
   }
   return objectName;
}

export function decodeTopology(topology: KontextTopology): KontextFeature[] {
   const objectName = getTopologyObjectName(topology);
   const decoded = feature(
      topology as never,
      topology.objects[objectName] as never
   ) as KontextFeature | KontextFeatureCollection;

   if (decoded.type !== "FeatureCollection") {
      throw new Error(translate("chart", "map.topologyNotCollection"));
   }

   return decoded.features.map((featureCandidate) =>
      normalizeFeatureOrientation(featureCandidate)
   );
}

export function getFeatureProperties(
   featureCandidate: KontextFeature
): FeatureProperties {
   const properties = featureCandidate.properties;
   if (!properties) {
      throw new Error(translate("chart", "map.topologyMissingProps"));
   }
   return properties;
}
