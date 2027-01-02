import Quote from "@editorjs/quote";
import { BlockIcons } from "@kontext-tech/common";
import { translate } from "@kontext-tech/i18n";
import type { QuoteBlock } from "@kontext-tech/schema";
import type { BlockPreviewProps } from "@notebook/types/notebook";
import React from "react";

export class CustomQuote extends Quote {
   static get toolbox() {
      return {
         title: translate("notebook", "toolbox.quote") as "Quote",
         icon: BlockIcons.quote
      };
   }

   static renderPreview({ data, className }: BlockPreviewProps) {
      const blockData = data as QuoteBlock["data"];

      return React.createElement(
         "blockquote",
         { className: `cdx-block ${className}` }, // Use EditorJS block class
         React.createElement("div", {
            className: "cdx-quote__text", // Use EditorJS quote text class
            dangerouslySetInnerHTML: { __html: blockData.text }
         }),
         blockData.caption &&
            React.createElement("cite", {
               className: "cdx-quote__caption", // Use EditorJS quote caption class
               dangerouslySetInnerHTML: { __html: blockData.caption }
            })
      );
   }

   /**
    */
}
