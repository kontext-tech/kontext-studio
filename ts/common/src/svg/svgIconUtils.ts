import {
   BarChart3,
   Code2,
   Database,
   Heading,
   Image,
   List,
   Minus,
   Quote as QuoteIcon,
   Table,
   Type
} from "lucide";

export type IconNode = [string, Record<string, string | number | undefined>][];

// Helper to convert Lucide IconNode to SVG string
const lucideToSvg = (
   iconNode: IconNode,
   size: number = 24,
   strokeWidth: number = 2
): string => {
   const renderIconNode = (node: IconNode): string => {
      return node
         .map(([tag, attrs]) => {
            const attributes = Object.entries(attrs)
               .filter(([, value]) => value !== undefined)
               .map(([key, value]) => `${key}="${value}"`)
               .join(" ");
            return `<${tag} ${attributes}></${tag}>`;
         })
         .join("");
   };

   const svgContent = renderIconNode(iconNode);

   return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="${strokeWidth}" stroke-linecap="round" stroke-linejoin="round">${svgContent}</svg>`;
};

// SVG strings for use in non-React contexts (like EditorJS)
// All icons are generated at 24px for optimal quality and scaled via CSS/containers
export const BlockIcons = {
   sql: lucideToSvg(Database, 24),
   chart: lucideToSvg(BarChart3, 24),
   header: lucideToSvg(Heading, 24),
   list: lucideToSvg(List, 24),
   quote: lucideToSvg(QuoteIcon, 24),
   code: lucideToSvg(Code2, 24),
   paragraph: lucideToSvg(Type, 24),
   delimiter: lucideToSvg(Minus, 24),
   table: lucideToSvg(Table, 24),
   image: lucideToSvg(Image, 24)
};
