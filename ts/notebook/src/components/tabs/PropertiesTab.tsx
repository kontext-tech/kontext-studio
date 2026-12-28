import { normalizeTag, validateTagFormat } from "@kontext-tech/common";
import { translate, useTranslation } from "@kontext-tech/i18n";
import { Checkbox, Form, Select } from "antd";
import React from "react";

const validateTags = (_: unknown, value: string[]) => {
   if (!value) return Promise.resolve();

   const invalidTags = value.filter((tag) => !validateTagFormat(tag));
   if (invalidTags.length > 0) {
      return Promise.reject(translate("notebook", "sidebar.tagsInvalid"));
   }
   return Promise.resolve();
};

interface PropertiesTabProps {
   readonly?: boolean;
   showArticleFields?: boolean;
   /** Whether to show the "Save as draft" option in article fields - defaults to true */
   showSaveAsDraft?: boolean;
}

const PropertiesTab: React.FC<PropertiesTabProps> = ({
   readonly = false,
   showArticleFields = false,
   showSaveAsDraft = true
}) => {
   const { t } = useTranslation("notebook");
   return (
      <>
         <Form.Item
            label={t("sidebar.tags")}
            name="tags"
            rules={[
               {
                  validator: validateTags,
                  validateTrigger: ["onChange", "onBlur"]
               }
            ]}
            normalize={(values: string[]) => values.map(normalizeTag)}
         >
            <Select
               mode="tags"
               placeholder={t("sidebar.tagsPlaceholder")}
               onKeyDown={(e: React.KeyboardEvent) => {
                  if (
                     e.key === "Space" &&
                     (e.target as HTMLInputElement).value === ""
                  ) {
                     e.preventDefault();
                  }
               }}
               tokenSeparators={[","]}
               disabled={readonly}
            />
         </Form.Item>

         {showArticleFields && showSaveAsDraft && (
            <Form.Item
               name="isDraft"
               valuePropName="checked"
               getValueFromEvent={(e) => e.target.checked}
            >
               <Checkbox disabled={readonly}>
                  {t("sidebar.saveAsDraft")}
               </Checkbox>
            </Form.Item>
         )}
      </>
   );
};

export default PropertiesTab;
