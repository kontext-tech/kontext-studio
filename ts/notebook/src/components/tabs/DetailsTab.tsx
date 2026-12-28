import { useTranslation } from "@kontext-tech/i18n";
import { Form, Input } from "antd";
import React from "react";

interface DetailsTabProps {
   readonly?: boolean;
   showArticleFields?: boolean;
}

const DetailsTab: React.FC<DetailsTabProps> = ({
   readonly = false,
   showArticleFields = false
}) => {
   const { t } = useTranslation("notebook");
   return (
      <>
         <Form.Item
            label={t("sidebar.description")}
            name="description"
            rules={[
               {
                  max: 1000,
                  message: t("sidebar.descriptionMax")
               }
            ]}
         >
            <Input.TextArea
               placeholder={t("sidebar.descriptionPlaceholder")}
               autoSize={{ minRows: 3, maxRows: 6 }}
               showCount
               maxLength={1000}
               disabled={readonly}
            />
         </Form.Item>

         {showArticleFields && (
            <Form.Item
               label={t("sidebar.keywords")}
               name="keyWords"
               rules={[
                  {
                     max: 128,
                     message: t("sidebar.keywordsMax")
                  }
               ]}
            >
               <Input
                  placeholder={t("sidebar.keywordsPlaceholder")}
                  disabled={readonly}
               />
            </Form.Item>
         )}
      </>
   );
};

export default DetailsTab;
