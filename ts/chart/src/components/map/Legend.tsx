// Vendored from kontext-viz packages/kontext-map/src/components/Legend.tsx @ 8604fd5,
// then adapted in kontext-studio: discrete pills became a continuous gradient bar.
import type { ContinuousLegend } from "./scales";

interface LegendProps {
   legend: ContinuousLegend | null;
}

export function Legend({ legend }: LegendProps) {
   if (!legend) {
      return (
         <p className="kontext-map-note">
            No joined metric values are available for the current view.
         </p>
      );
   }

   return (
      <div className="kontext-map-legend" aria-label="Metric legend">
         <span className="kontext-map-legend__label">{legend.minLabel}</span>
         <span
            aria-hidden="true"
            className="kontext-map-legend__bar"
            style={{
               background: `linear-gradient(to right, ${legend.stops.join(", ")})`
            }}
         />
         <span className="kontext-map-legend__label">{legend.maxLabel}</span>
      </div>
   );
}
