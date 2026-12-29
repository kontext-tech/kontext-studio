import React from "react";

export interface BlockSummaryCardProps {
   className?: string;
   borderBottom?: string;
   background?: string;
   padding?: string | number;
   wrap?: boolean;
   leftGap?: number;
   leftClassName?: string;
   leftStyle?: React.CSSProperties;
   left: React.ReactNode;
   rightClassName?: string;
   right?: React.ReactNode;
   rightStyle?: React.CSSProperties;
}

/** Shared header row for notebook blocks (code, SQL, mermaid). */
export const BlockSummaryCard: React.FC<BlockSummaryCardProps> = ({
   className,
   borderBottom = "none",
   background,
   padding = "8px 12px",
   wrap = false,
   leftGap = 8,
   leftClassName,
   leftStyle,
   left,
   rightClassName,
   right,
   rightStyle
}) => (
   <div
      className={className}
      style={{
         display: "flex",
         alignItems: "center",
         justifyContent: "space-between",
         flexWrap: wrap ? "wrap" : undefined,
         padding,
         borderBottom,
         background,
         gap: 12
      }}
   >
      <div
         className={leftClassName}
         style={{
            display: "flex",
            alignItems: "center",
            gap: leftGap,
            flex: "1 1 auto",
            minWidth: 0,
            ...leftStyle
         }}
      >
         {left}
      </div>
      {right ? (
         <div
            className={rightClassName}
            style={{
               display: "flex",
               alignItems: "center",
               gap: 8,
               flex: "0 0 auto",
               marginLeft: "auto",
               ...rightStyle
            }}
         >
            {right}
         </div>
      ) : null}
   </div>
);
