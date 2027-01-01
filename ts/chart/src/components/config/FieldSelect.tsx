import { useTranslation } from "@kontext-tech/i18n";
import { Col, Row, Select, Typography } from "antd";
import React from "react";
import type { Field } from "../../types";

const { Option } = Select;
const { Text } = Typography;

export interface FieldSelectProps {
   value?: string;
   availableColumns: Field[];
   onChange: (value: string) => void;
   placeholder: string;
   disabled?: boolean;
   allowClear?: boolean;
   includeNone?: boolean;
   disabledValues?: string[];
}

export const FieldSelect: React.FC<FieldSelectProps> = ({
   value,
   availableColumns,
   onChange,
   placeholder,
   disabled = false,
   allowClear = false,
   includeNone = false,
   disabledValues = []
}) => {
   const { t } = useTranslation("chart");

   return (
      <Select
         value={value}
         onChange={(next?: string) => onChange(next ?? "")}
         style={{ width: "100%" }}
         disabled={disabled}
         placeholder={placeholder}
         allowClear={allowClear}
      >
         {includeNone && <Option value="">{t("config.none")}</Option>}
         {availableColumns.map((col) => (
            <Option
               key={col.name}
               value={col.name}
               disabled={disabledValues.includes(col.name)}
            >
               {col.name} ({col.type})
            </Option>
         ))}
      </Select>
   );
};

export interface FieldRowProps extends FieldSelectProps {
   label: React.ReactNode;
   required?: boolean;
}

export const FieldRow: React.FC<FieldRowProps> = ({
   label,
   required = false,
   ...selectProps
}) => (
   <Row align="middle" gutter={[8, 0]}>
      <Col span={8}>
         <Text strong>
            {label}
            {required && (
               <>
                  {" "}
                  <Text type="danger">*</Text>
               </>
            )}
         </Text>
      </Col>
      <Col span={16}>
         <FieldSelect {...selectProps} />
      </Col>
   </Row>
);
