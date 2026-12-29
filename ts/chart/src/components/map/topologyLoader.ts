import { translate } from "@kontext-tech/i18n";
import type { TabularData } from "@kontext-tech/schema";
import {
   decodeTopology,
   type KontextFeature,
   type KontextTopology,
   type LevelCode,
   type SourceCode
} from "./topology";
import type { MetricRow } from "./scales";

/**
 * Levels distributed inside the app bundle (app/public/map-data). All other
 * levels resolve through the latest map-data-vN GitHub release.
 */
const BUNDLED_ASSETS: Partial<Record<`${SourceCode}/${LevelCode}`, string>> = {
   "au/ste": "/map-data/au-ste.topojson.gz",
   "au/sa3": "/map-data/au-sa3.topojson.gz",
   "au/lga": "/map-data/au-lga.topojson.gz"
};

export interface MapDataManifest {
   map_data_version: number;
   levels: Record<
      string,
      {
         asset: string;
         sha256: string;
         bytes: number;
         etag: string;
         source_version: string;
         feature_count: number;
      }
   >;
}

/**
 * Release-asset discovery. Studio's repo hosts product releases on
 * `releases/latest`, so the map-data release must be found by listing
 * releases and filtering the map-data- tag prefix. One small public API
 * call per session at most (module memo + CacheStorage).
 */
const GITHUB_RELEASES_API_URL =
   "https://api.github.com/repos/kontext-tech/kontext-studio/releases";
const MAP_DATA_TAG_PREFIX = "map-data-";
const CACHE_NAME = "kontext-map-topology";

let manifestMemo: Promise<ResolvedTopologySource> | null = null;

/**
 * Thrown when no map-data release is published and the level is not bundled.
 * The UI maps this to a friendlier explanatory state than a network error.
 */
export class NoMapDataReleaseError extends Error {
   readonly code = "NO_MAP_DATA_RELEASE";

   constructor() {
      super(translate("chart", "map.noReleaseError"));
      this.name = "NoMapDataReleaseError";
   }
}

/**
 * Thrown when a release exists but the requested level is missing from it.
 */
export class MapLevelUnavailableError extends Error {
   readonly code = "MAP_LEVEL_UNAVAILABLE";

   constructor(levelKey: string, version: number) {
      super(
         translate("chart", "map.levelUnavailableError", {
            level: levelKey,
            version
         })
      );
      this.name = "MapLevelUnavailableError";
   }
}

/**
 * Join chart data rows onto topology features: one MetricRow per row whose
 * regionIdField is present and whose valueField parses as a finite number.
 */
export function buildMetricRows(
   data: TabularData,
   regionIdField: string,
   valueField: string
): MetricRow[] {
   const rows: MetricRow[] = [];
   for (const row of data) {
      const kvId = row[regionIdField];
      if (kvId === undefined || kvId === null) {
         continue;
      }
      const rawValue = row[valueField];
      // Blank CSV cells read as NaN with Number(), but whitespace-only data
      // ("", " ") would coerce to 0 — treat them as no data.
      if (
         (typeof rawValue === "string" && rawValue.trim() === "") ||
         rawValue === null
      ) {
         continue;
      }
      const value = Number(rawValue);
      if (!Number.isFinite(value)) {
         continue;
      }
      rows.push({ kv_id: String(kvId), value });
   }
   return rows;
}

async function openCache(): Promise<Cache | null> {
   if (typeof caches === "undefined") {
      return null;
   }
   try {
      return await caches.open(CACHE_NAME);
   } catch {
      return null;
   }
}

async function decompressGzip(buffer: ArrayBuffer): Promise<string> {
   const stream = new Blob([buffer])
      .stream()
      .pipeThrough(new DecompressionStream("gzip"));
   return await new Response(stream).text();
}

async function sha256Hex(buffer: ArrayBuffer): Promise<string> {
   const digest = await crypto.subtle.digest("SHA-256", buffer);
   return Array.from(new Uint8Array(digest))
      .map((byte) => byte.toString(16).padStart(2, "0"))
      .join("");
}

async function fetchTopojson(
   url: string,
   cacheKey: string,
   expectedSha256?: string,
   usePersistentCache = true
): Promise<KontextFeature[]> {
   const cache = usePersistentCache ? await openCache() : null;
   if (cache) {
      const cached = await cache.match(cacheKey);
      if (cached) {
         return decodeTopology(JSON.parse(await cached.text()));
      }
   }

   const response = await fetch(url);
   if (!response.ok) {
      throw new Error(
         translate("chart", "map.fetchFailed", {
            status: response.status,
            url
         })
      );
   }
   const buffer = await response.arrayBuffer();

   if (expectedSha256) {
      const actualSha = await sha256Hex(buffer);
      if (actualSha !== expectedSha256) {
         throw new Error(translate("chart", "map.checksumMismatch", { url }));
      }
   }

   // Detect gzip payloads by magic bytes rather than the URL: some static
   // hosts transparently gunzip .gz files (Content-Encoding), some do not.
   const bytes = new Uint8Array(buffer);
   const isGzip = bytes.length > 2 && bytes[0] === 0x1f && bytes[1] === 0x8b;
   const text = isGzip
      ? await decompressGzip(buffer)
      : new TextDecoder().decode(buffer);

   let parsed: unknown;
   try {
      parsed = JSON.parse(text);
   } catch {
      throw new Error(translate("chart", "map.notValidJson", { url }));
   }

   if (cache) {
      // Cache the decompressed topology text, keyed by content sha for
      // remote assets — cache hits therefore skip download, decompression
      // and checksum verification in one lookup.
      await cache.put(
         cacheKey,
         new Response(text, { headers: { "content-type": "application/json" } })
      );
   }

   return decodeTopology(parsed as KontextTopology);
}

export interface ResolvedTopologySource {
   /** Base URL prepended to the manifest's per-level asset names. */
   baseUrl: string;
   manifest: MapDataManifest;
   /** True when served from this app's origin (dev/local pipeline output). */
   sameOrigin: boolean;
}

async function loadManifest(): Promise<ResolvedTopologySource> {
   if (!manifestMemo) {
      manifestMemo = (async () => {
         // Local-first: the studio server mounts the kontext-map-data
         // pipeline output at /map-data in source checkouts when present.
         // A SPA fallback also answers /map-data/* with 200 HTML, so accept
         // the response only when it parses as a real manifest; otherwise
         // fall through to the published release.
         try {
            const localResponse = await fetch("/map-data/manifest.json");
            if (localResponse.ok) {
               const manifest = (await localResponse.json()) as MapDataManifest;
               if (manifest.levels && manifest.map_data_version) {
                  return { baseUrl: "/map-data/", manifest, sameOrigin: true };
               }
            }
         } catch {
            // Not a local pipeline output; use the published release below.
         }

         const response = await fetch(
            `${GITHUB_RELEASES_API_URL}?per_page=100`
         );
         if (!response.ok) {
            throw new Error(
               translate("chart", "map.releaseLookupFailed", {
                  status: response.status
               })
            );
         }
         const releases = (await response.json()) as Array<{
            tag_name: string;
         }>;
         const mapDataRelease = releases.find((release) =>
            release.tag_name.startsWith(MAP_DATA_TAG_PREFIX)
         );
         if (!mapDataRelease) {
            throw new NoMapDataReleaseError();
         }

         const baseUrl = `https://github.com/kontext-tech/kontext-studio/releases/download/${mapDataRelease.tag_name}/`;
         const manifestResponse = await fetch(`${baseUrl}manifest.json`);
         if (!manifestResponse.ok) {
            throw new Error(
               translate("chart", "map.manifestFetchFailed", {
                  status: manifestResponse.status
               })
            );
         }
         return {
            baseUrl,
            manifest: (await manifestResponse.json()) as MapDataManifest,
            sameOrigin: false
         };
      })().catch((error: unknown) => {
         // Never pin a rejected promise: the next level selection must be
         // able to retry the lookup once the network or release returns.
         manifestMemo = null;
         throw error;
      });
   }
   return manifestMemo;
}

export async function loadTopologyFeatures(
   sourceCode: SourceCode,
   levelCode: LevelCode
): Promise<KontextFeature[]> {
   const key: `${SourceCode}/${LevelCode}` = `${sourceCode}/${levelCode}`;
   const bundledAsset = BUNDLED_ASSETS[key];

   if (bundledAsset) {
      return fetchTopojson(bundledAsset, bundledAsset, undefined, false);
   }

   const { baseUrl, manifest, sameOrigin } = await loadManifest();
   const level = manifest.levels[key];
   if (!level) {
      throw new MapLevelUnavailableError(key, manifest.map_data_version);
   }

   if (sameOrigin) {
      // Local pipeline output is trusted; skip checksum round-trip.
      return fetchTopojson(
         `${baseUrl}${level.asset}`,
         `https://kontext-map-data/${level.sha256}`,
         undefined
      );
   }

   return fetchTopojson(
      `${baseUrl}${level.asset}`,
      `https://kontext-map-data/${level.sha256}`,
      level.sha256
   );
}
