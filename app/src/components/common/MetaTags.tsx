import type { FC } from "react";

export interface MetaTagsProps {
   title: string;
   subTitle?: string;
   description?: string;
   projectName?: string;
}

const MetaTags: FC<MetaTagsProps> = ({
   title,
   subTitle,
   description,
   projectName
}) => {
   let constructedTitle = title;
   if (subTitle) {
      constructedTitle = `${subTitle} - ${constructedTitle}`;
   }
   if (projectName && title !== projectName) {
      constructedTitle = `${constructedTitle} - ${projectName}`;
   }

   return (
      <>
         <title>{`${constructedTitle} - Kontext`}</title>
         {description ? (
            <meta name="description" content={description} />
         ) : null}
      </>
   );
};

export default MetaTags;
