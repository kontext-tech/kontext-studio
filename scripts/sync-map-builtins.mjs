#!/usr/bin/env node
// Re-sync the bundled map topology assets (app/public/map-data) from a
// published map-data-vN release in this repo. Run manually after a
// map-data release. Node instead of bash so the Windows desktop build path
// works the same way as scripts/sync-app-assets.mjs.
//
// Usage: node scripts/sync-map-builtins.mjs [tag]   (default: latest map-data-*)
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const REPO = "kontext-tech/kontext-studio";
const BUNDLED = ["au/ste", "au/sa3", "au/lga"];
const repoRoot = path.resolve(
   path.dirname(fileURLToPath(import.meta.url)),
   ".."
);
const dest = path.join(repoRoot, "app/public/map-data");

function usage() {
   const tags = execFileSync("gh", [
      "api",
      `repos/${REPO}/releases`,
      "--paginate",
      "--jq",
      ".[].tag_name"
   ])
      .toString()
      .split("\n")
      .filter((t) => t.startsWith("map-data-"));
   if (tags.length === 0) {
      console.error("No map-data-* release found.");
      process.exit(1);
   }
   return tags[0];
}

const tag = process.argv[2] ?? usage();
console.log(`Syncing bundled map data from ${tag}...`);
fs.mkdirSync(dest, { recursive: true });

const manifestUrl = `https://github.com/${REPO}/releases/download/${tag}/manifest.json`;
const manifest = await (await fetch(manifestUrl)).json();

for (const key of BUNDLED) {
   const level = manifest.levels[key];
   if (!level) {
      console.error(`Manifest ${manifestUrl} does not include ${key}.`);
      process.exit(1);
   }
   const assetUrl = `https://github.com/${REPO}/releases/download/${tag}/${level.asset}`;
   const asset = Buffer.from(await (await fetch(assetUrl)).arrayBuffer());
   const actual = createHash("sha256").update(asset).digest("hex");
   if (actual !== level.sha256) {
      console.error(
         `sha256 mismatch for ${level.asset}: expected ${level.sha256}, got ${actual}`
      );
      process.exit(1);
   }
   const out = path.join(dest, level.asset);
   fs.writeFileSync(out, asset);
   console.log(`  ${out} (sha256 ok)`);
}

console.log(`Bundled map data synced from ${tag}.`);
