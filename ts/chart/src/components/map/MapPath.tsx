// Vendored from kontext-viz packages/kontext-map/src/components/MapPath.tsx @ 8604fd5.
import { useTranslation } from "@kontext-tech/i18n";
import React from "react";
import type { KontextFeature } from "./topology";
import { getFeatureProperties } from "./topology";

interface MapPathProps {
   feature: KontextFeature;
   pathData: string;
   fill: string;
   isActive: boolean;
   isInteractive: boolean;
   onSelectRegion: (feature: KontextFeature) => void;
}

export const MapPath = React.memo(function MapPath({
   feature,
   pathData,
   fill,
   isActive,
   isInteractive,
   onSelectRegion
}: MapPathProps) {
   const { t } = useTranslation("chart");
   const properties = getFeatureProperties(feature);

   return (
      <path
         aria-label={t("map.regionAria", { name: properties.kv_name })}
         className={`kontext-map-region${isActive ? " is-active" : ""}${
            isInteractive ? " is-clickable" : ""
         }`}
         d={pathData}
         fill={fill}
         role={isInteractive ? "button" : "img"}
         stroke="var(--kontext-map-region-stroke)"
         strokeWidth={0.55}
         tabIndex={isInteractive ? 0 : -1}
         onClick={() => onSelectRegion(feature)}
         onKeyDown={(event) => {
            if (!isInteractive) {
               return;
            }

            if (event.key === "Enter" || event.key === " ") {
               event.preventDefault();
               onSelectRegion(feature);
            }
         }}
      >
         <title>{properties.kv_name}</title>
      </path>
   );
});
