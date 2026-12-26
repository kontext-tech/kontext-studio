import type { FC } from "react";

export interface MetaTagsProps {
   title: string;
   subTitle?: string;
   projectName?: string;
}

const MetaTags: FC<MetaTagsProps> = ({ title, subTitle, projectName }) => {
   let constructedTitle = title;
   if (subTitle) {
      constructedTitle = `${subTitle} - ${constructedTitle}`;
   }
   if (projectName && title !== projectName) {
      constructedTitle = `${constructedTitle} - ${projectName}`;
   }

   return <title>{`${constructedTitle} - Kontext`}</title>;
};

export default MetaTags;
