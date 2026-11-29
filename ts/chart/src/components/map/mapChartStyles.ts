/**
 * Styles for the vendored map render core, injected once as a <style> tag.
 * A string stylesheet (rather than a CSS module import) keeps the prebuilt
 * dist self-contained — the app consumes compiled JS from this package.
 */
const MAP_CHART_CSS = `
.kontext-map-canvas {
   position: relative;
   border-radius: 12px;
   overflow: hidden;
   background: var(--kontext-map-sea);
}
.kontext-map-svg {
   display: block;
   width: 100%;
   height: auto;
}
.kontext-map-region {
   stroke: var(--kontext-map-region-stroke);
   transition: fill 180ms ease, opacity 180ms ease, stroke-width 180ms ease;
}
.kontext-map-viewport.is-dense .kontext-map-region {
   stroke-width: 0.25;
}
.kontext-map-zoom {
   position: absolute;
   top: 12px;
   right: 12px;
   display: flex;
   flex-direction: column;
   gap: 4px;
   z-index: 5;
}
.kontext-map-zoom button {
   width: 28px;
   height: 28px;
   border-radius: 8px;
   border: 1px solid color-mix(in srgb, var(--kontext-map-stroke) 45%, transparent);
   background: color-mix(in srgb, var(--kontext-map-stroke) 12%, transparent);
   color: var(--kontext-map-label);
   font: 600 14px/1 sans-serif;
   cursor: pointer;
}
.kontext-map-zoom button:hover {
   background: color-mix(in srgb, var(--kontext-map-stroke) 22%, transparent);
}
.kontext-map-zoom button:focus-visible {
   outline: 2px solid var(--kontext-map-label);
}
.kontext-map-region.is-clickable:hover,
.kontext-map-region.is-clickable:focus-visible {
   opacity: 0.96;
   stroke-width: 1.9;
   outline: none;
}
.kontext-map-region.is-active {
   stroke-width: 2.3;
}
.kontext-map-label-layer {
   pointer-events: none;
}
.kontext-map-label {
   fill: var(--kontext-map-label);
   font: 600 12px/1 sans-serif;
   letter-spacing: 0.01em;
   paint-order: stroke;
   stroke: var(--kontext-map-sea);
   stroke-linejoin: round;
   stroke-width: 4px;
}
.kontext-map-status {
   display: grid;
   place-items: center;
   min-height: 320px;
   padding: 32px;
}
.kontext-map-legend {
   display: flex;
   align-items: center;
   gap: 10px;
   margin-top: 8px;
}
.kontext-map-legend__bar {
   flex: 0 1 220px;
   height: 8px;
   border-radius: 999px;
   border: 1px solid color-mix(in srgb, var(--kontext-map-stroke) 30%, transparent);
}
.kontext-map-legend__label {
   font-size: 12px;
   color: var(--kontext-map-label);
   font-variant-numeric: tabular-nums;
}
.kontext-map-note {
   color: var(--kontext-map-stroke);
}
`;

const STYLE_ID = "kontext-map-chart-styles";

let stylesInjected = false;

export function ensureMapChartStyles(): void {
   if (stylesInjected || typeof document === "undefined") {
      return;
   }
   if (document.getElementById(STYLE_ID)) {
      stylesInjected = true;
      return;
   }
   const style = document.createElement("style");
   style.id = STYLE_ID;
   style.textContent = MAP_CHART_CSS;
   document.head.appendChild(style);
   stylesInjected = true;
}
