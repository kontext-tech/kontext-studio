import { useTranslation } from "@kontext-tech/i18n";
import { NumberFormat } from "@kontext-tech/schema";
import { Select, Typography } from "antd";
import React from "react";

const { Text } = Typography;
const { Option } = Select;

export interface NumberFormatSelectProps {
   value?: NumberFormat;
   onChange: (value: NumberFormat) => void;
   disabled?: boolean;
}

export const NumberFormatSelect: React.FC<NumberFormatSelectProps> = ({
   value = "short",
   onChange,
   disabled = false
}) => {
   const { t } = useTranslation("chart");

   return (
      <div>
         <Text strong>{t("builder.numberFormat")}</Text>
         <br />
         <Select
            value={value}
            onChange={onChange}
            style={{ width: "100%", marginTop: 8 }}
            disabled={disabled}
         >
            <Option value="short">{t("numberFormatOptions.short")}</Option>
            <Option value="none">{t("numberFormatOptions.none")}</Option>
            <Option value="thousands">
               {t("numberFormatOptions.thousands")}
            </Option>
            <Option value="millions">
               {t("numberFormatOptions.millions")}
            </Option>
            <Option value="billions">
               {t("numberFormatOptions.billions")}
            </Option>
         </Select>
      </div>
   );
};
