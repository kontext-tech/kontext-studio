import Delimiter from "@editorjs/delimiter";
import { BlockIcons } from "@kontext-tech/common";
import { translate } from "@kontext-tech/i18n";
import type { BlockPreviewProps } from "@notebook/types/notebook";
import React from "react";

export class CustomDelimiter extends Delimiter {
   static get toolbox() {
      return {
         title: translate("notebook", "toolbox.delimiter"),
         icon: BlockIcons.delimiter
      };
   }

   static renderPreview({ className }: BlockPreviewProps) {
      return React.createElement("hr", {
         className: `notebook-preview__delimiter ${className}` // Use preview-specific class
      });
   }

   /**
    */
}
