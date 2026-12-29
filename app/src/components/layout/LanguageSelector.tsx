import { GlobalOutlined } from "@kontext-tech/icons";
import { LOCALE_OPTIONS, useLocale, useTranslation } from "@kontext-tech/i18n";
import { Button, Dropdown } from "antd";
import type React from "react";

export interface LanguageSelectorProps {
   showText?: boolean;
   buttonStyle?: React.CSSProperties;
   placement?:
      "bottom" | "bottomLeft" | "bottomRight" | "top" | "topLeft" | "topRight";
}

const LanguageSelector = ({
   showText = false,
   buttonStyle,
   placement = "bottomRight"
}: LanguageSelectorProps) => {
   const { t } = useTranslation("common");
   const { locale, setLocale } = useLocale();
   const currentLocale =
      LOCALE_OPTIONS.find((option) => option.value === locale) ??
      LOCALE_OPTIONS[0];

   const menuItems = LOCALE_OPTIONS.map((option) => ({
      key: option.value,
      label: option.label,
      onClick: () => {
         void setLocale(option.value);
      }
   }));

   return (
      <Dropdown
         menu={{ items: menuItems, selectedKeys: [locale] }}
         trigger={["click"]}
         placement={placement}
      >
         <Button
            type="text"
            title={t("language.changeLanguage")}
            aria-label={t("language.changeLanguage")}
            icon={<GlobalOutlined />}
            style={{
               cursor: "pointer",
               display: "flex",
               alignItems: "center",
               gap: showText ? 8 : 0,
               ...buttonStyle
            }}
         >
            {showText && currentLocale.label}
         </Button>
      </Dropdown>
   );
};

export default LanguageSelector;
