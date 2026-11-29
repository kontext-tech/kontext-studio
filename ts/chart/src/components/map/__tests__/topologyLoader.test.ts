import { gzipSync } from "node:zlib";
import crypto from "node:crypto";

const TOPOLOGY_JSON = JSON.stringify({
   type: "Topology",
   transform: { scale: [1, 1], translate: [0, 0] },
   objects: {
      data: {
         type: "GeometryCollection",
         geometries: [
            {
               type: "Polygon",
               arcs: [[0]],
               properties: {
                  kv_id: "A1",
                  kv_name: "Alpha",
                  kv_parent_id: null
               }
            },
            {
               type: "Polygon",
               arcs: [[0]],
               properties: {
                  kv_id: "A2",
                  kv_name: "Beta",
                  kv_parent_id: null
               }
            }
         ]
      }
   },
   arcs: [
      [
         [0, 0],
         [10, 0],
         [10, 10],
         [0, 10],
         [0, 0]
      ]
   ],
   bbox: [0, 0, 10, 10]
});

function gzBytes(): ArrayBuffer {
   return new Uint8Array(gzipSync(Buffer.from(TOPOLOGY_JSON))).buffer;
}

function sha256(buf: ArrayBuffer): string {
   return crypto.createHash("sha256").update(Buffer.from(buf)).digest("hex");
}

function makeResponse(body: unknown): Response {
   if (body instanceof ArrayBuffer) {
      return new Response(body, { status: 200 });
   }
   return new Response(JSON.stringify(body), {
      status: 200,
      headers: { "content-type": "application/json" }
   });
}

afterEach(() => {
   jest.restoreAllMocks();
});

describe("buildMetricRows", () => {
   it("joins rows to region ids and drops invalid values", async () => {
      const { buildMetricRows } = await import("../topologyLoader");
      const rows = [
         { kv_id: "A1", population: 10 },
         { kv_id: "A2", population: "5" },
         { kv_id: null, population: 3 },
         { kv_id: "A3", population: "not-a-number" },
         { population: 7 }
      ];
      const result = buildMetricRows(rows, "kv_id", "population");
      expect(result).toEqual([
         { kv_id: "A1", value: 10 },
         { kv_id: "A2", value: 5 }
      ]);
   });
});

describe("loadTopologyFeatures", () => {
   // Fresh fixture per construction: Response construction can consume
   // ArrayBuffers, so tests must not share one buffer instance.
   function fixture(): { ga: ArrayBuffer; manifest: Record<string, unknown> } {
      const ga = gzBytes();
      return {
         ga,
         manifest: {
            map_data_version: 3,
            levels: {
               "au/sa4": {
                  asset: "au-sa4.topojson.gz",
                  sha256: sha256(ga),
                  bytes: ga.byteLength,
                  etag: sha256(ga),
                  source_version: "2025",
                  feature_count: 2
               },
               "au/ste": {
                  asset: "au-ste.topojson.gz",
                  sha256: sha256(ga),
                  bytes: ga.byteLength,
                  etag: sha256(ga),
                  source_version: "2025",
                  feature_count: 2
               }
            }
         }
      };
   }

   function mockFetch(mapping: Record<string, unknown>): jest.Mock {
      const fetchMock = jest.fn((input: string) => {
         const url = String(input);
         for (const [pattern, body] of Object.entries(mapping)) {
            if (url === pattern) {
               return Promise.resolve(makeResponse(body));
            }
         }
         return Promise.resolve(new Response("not found", { status: 404 }));
      });
      global.fetch = fetchMock as unknown as typeof fetch;
      return fetchMock;
   }

   it("resolves bundled levels from app assets", async () => {
      const { loadTopologyFeatures } = await import("../topologyLoader");
      const fetchMock = mockFetch({
         "/map-data/au-sa3.topojson.gz": fixture().ga
      });

      const features = await loadTopologyFeatures("au", "sa3");

      expect(features).toHaveLength(2);
      expect(features[0].properties.kv_id).toBe("A1");
      expect(fetchMock).toHaveBeenCalledWith("/map-data/au-sa3.topojson.gz");
   });

   it("prefers a same-origin /map-data pipeline mount over GitHub releases", async () => {
      jest.resetModules();
      const { loadTopologyFeatures } = await import("../topologyLoader");
      const { ga, manifest } = fixture();
      const fetchMock = mockFetch({
         "/map-data/manifest.json": manifest,
         "/map-data/au-ste.topojson.gz": ga
      });

      const features = await loadTopologyFeatures("au", "ste");

      expect(features).toHaveLength(2);
      const requestedUrls = fetchMock.mock.calls.map(([input]) =>
         String(input)
      );
      expect(requestedUrls).toContain("/map-data/au-ste.topojson.gz");
      expect(requestedUrls.some((url) => url.includes("api.github.com"))).toBe(
         false
      );
   });

   it("resolves remote levels through the latest map-data release manifest", async () => {
      jest.resetModules();
      const { loadTopologyFeatures } = await import("../topologyLoader");
      const { ga, manifest } = fixture();
      mockFetch({
         "https://api.github.com/repos/kontext-tech/kontext-studio/releases?per_page=100":
            [{ tag_name: "v0.266.0" }, { tag_name: "map-data-v3" }],
         "https://github.com/kontext-tech/kontext-studio/releases/download/map-data-v3/manifest.json":
            manifest,
         "https://github.com/kontext-tech/kontext-studio/releases/download/map-data-v3/au-ste.topojson.gz":
            ga
      });

      const features = await loadTopologyFeatures("au", "ste");

      expect(features).toHaveLength(2);
      expect(features[1].properties.kv_id).toBe("A2");
   });

   it("rejects assets whose sha256 does not match the manifest", async () => {
      jest.resetModules();
      const { loadTopologyFeatures } = await import("../topologyLoader");
      const { ga, manifest } = fixture();
      const tampered = { ...manifest };
      (tampered.levels as Record<string, { sha256: string }>)["au/ste"].sha256 =
         "0".repeat(64);
      mockFetch({
         "https://api.github.com/repos/kontext-tech/kontext-studio/releases?per_page=100":
            [{ tag_name: "map-data-v3" }],
         "https://github.com/kontext-tech/kontext-studio/releases/download/map-data-v3/manifest.json":
            tampered,
         "https://github.com/kontext-tech/kontext-studio/releases/download/map-data-v3/au-ste.topojson.gz":
            ga
      });

      await expect(loadTopologyFeatures("au", "ste")).rejects.toThrow(
         /checksum mismatch/
      );
   });

   it("rejects levels missing from the manifest", async () => {
      jest.resetModules();
      const { loadTopologyFeatures } = await import("../topologyLoader");
      const { manifest } = fixture();
      delete (manifest.levels as Record<string, unknown>)["au/sa4"];
      mockFetch({
         "https://api.github.com/repos/kontext-tech/kontext-studio/releases?per_page=100":
            [{ tag_name: "map-data-v3" }],
         "https://github.com/kontext-tech/kontext-studio/releases/download/map-data-v3/manifest.json":
            manifest
      });

      await expect(loadTopologyFeatures("au", "sa4")).rejects.toThrow(
         /not available/
      );
   });

   it("writes and reuses the CacheStorage cache for remote assets", async () => {
      jest.resetModules();
      const { loadTopologyFeatures } = await import("../topologyLoader");
      const { ga, manifest } = fixture();
      const store = new Map<string, Response>();
      const storeApi = {
         match: jest.fn(async (key: string) => store.get(key) ?? undefined),
         put: jest.fn(async (key: string, response: Response) => {
            store.set(key, response);
         })
      };
      (global as { caches?: unknown }).caches = {
         open: jest.fn(async () => storeApi)
      };
      const fetchMock = mockFetch({
         "https://api.github.com/repos/kontext-tech/kontext-studio/releases?per_page=100":
            [{ tag_name: "map-data-v3" }],
         "https://github.com/kontext-tech/kontext-studio/releases/download/map-data-v3/manifest.json":
            manifest,
         "https://github.com/kontext-tech/kontext-studio/releases/download/map-data-v3/au-ste.topojson.gz":
            ga
      });

      await loadTopologyFeatures("au", "ste");
      await loadTopologyFeatures("au", "ste");

      const fetchCount = fetchMock.mock.calls.filter(([input]) =>
         String(input).endsWith("au-ste.topojson.gz")
      ).length;
      expect(fetchCount).toBe(1);
      delete (global as { caches?: unknown }).caches;
   });
});
