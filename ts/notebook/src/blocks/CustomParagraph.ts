import Paragraph from "@editorjs/paragraph";
import { BlockIcons } from "@kontext-tech/common";
import { translate } from "@kontext-tech/i18n";
import type { ParagraphBlock } from "@kontext-tech/schema";
import type { BlockPreviewProps } from "@notebook/types/notebook";
import React from "react";

export class CustomParagraph extends Paragraph {
   static get toolbox() {
      return {
         title: translate("notebook", "toolbox.text"),
         icon: BlockIcons.paragraph
      };
   }

   static renderPreview({ data, className }: BlockPreviewProps) {
      const blockData = data as ParagraphBlock["data"];
      if (!blockData.text?.trim()) return null;

      return React.createElement("div", {
         className: `cdx-block ${className}`, // Use EditorJS block class
         dangerouslySetInnerHTML: { __html: blockData.text }
      });
   }

   /**
    */
}
