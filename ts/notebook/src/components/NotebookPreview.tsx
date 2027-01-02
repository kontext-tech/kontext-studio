import {
   ChartBlock,
   CustomCode,
   CustomDelimiter,
   CustomHeader,
   CustomImage,
   CustomList,
   CustomParagraph,
   CustomQuote,
   CustomTable,
   MermaidBlock,
   SqlBlock
} from "@notebook/blocks";
import { useTranslation } from "@kontext-tech/i18n";
import type { NotebookBlock, NotebookDocument } from "@kontext-tech/schema";
import type { BlockPreviewProps } from "@notebook/types/notebook";
import { Typography } from "antd";
import React from "react";
import "../styles/editorjs-theme.css";

const { Text } = Typography;

type PreviewRenderer = (props: BlockPreviewProps) => React.ReactElement | null;

// Block renderPreview methods narrow `data` to their own block shape, while
// the preview loop holds the block union; validate once at the boundary.
const toPreviewRenderer = (renderer: unknown): PreviewRenderer =>
   renderer as PreviewRenderer;

const PREVIEW_RENDERERS: Record<string, PreviewRenderer> = {
   paragraph: toPreviewRenderer(CustomParagraph.renderPreview),
   header: toPreviewRenderer(CustomHeader.renderPreview),
   list: toPreviewRenderer(CustomList.renderPreview),
   code: toPreviewRenderer(CustomCode.renderPreview),
   quote: toPreviewRenderer(CustomQuote.renderPreview),
   table: toPreviewRenderer(CustomTable.renderPreview),
   delimiter: toPreviewRenderer(CustomDelimiter.renderPreview),
   image: toPreviewRenderer(CustomImage.renderPreview),
   sql: toPreviewRenderer(SqlBlock.renderPreview),
   chart: toPreviewRenderer(ChartBlock.renderPreview),
   mermaid: toPreviewRenderer(MermaidBlock.renderPreview)
};

interface NotebookPreviewProps {
   document: NotebookDocument;
   className?: string;
   style?: React.CSSProperties;
   instanceId?: string;
}

interface BlockRendererProps {
   block: NotebookBlock;
   index: number;
   instanceId?: string;
}

/**
 * Renders individual blocks in readonly preview mode
 */
const BlockRenderer: React.FC<BlockRendererProps> = ({
   block,
   index,
   instanceId
}) => {
   const { t } = useTranslation("notebook");
   const renderer = PREVIEW_RENDERERS[block.type];
   const rendered = renderer ? (
      renderer({ data: block.data, className: "", instanceId })
   ) : (
      <div className="notebook-preview__unknown-block">
         <Text type="secondary">
            {t("preview.unknownBlockType", {
               type: (block as { type: string }).type
            })}
         </Text>
      </div>
   );

   return (
      <div
         key={block.id || index}
         className={`notebook-preview__block notebook-preview__block--${block.type}`}
      >
         {rendered}
      </div>
   );
};

/**
 * NotebookPreview component for displaying notebook content in readonly mode
 */
const NotebookPreview: React.FC<NotebookPreviewProps> = ({
   document,
   className = "",
   style,
   instanceId
}) => {
   const { t } = useTranslation("notebook");

   if (!document?.blocks || document.blocks.length === 0) {
      return (
         <div
            className={`notebook-preview notebook-preview--empty ${className}`}
            style={style}
         >
            <div className="notebook-preview__empty-state">
               <Text type="secondary">{t("preview.empty")}</Text>
            </div>
         </div>
      );
   }

   return (
      <div className={`notebook-preview ${className}`} style={style}>
         <div className="notebook-preview__content">
            {document.blocks.map((block, index) => (
               <BlockRenderer
                  key={block.id || index}
                  block={block}
                  index={index}
                  instanceId={instanceId}
               />
            ))}
         </div>
      </div>
   );
};

export default NotebookPreview;
