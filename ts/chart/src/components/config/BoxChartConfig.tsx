import { useTranslation } from "@kontext-tech/i18n";
import {
   BoxChartTypeSchema,
   type BoxChartConfig as BoxChartConfigType
} from "@kontext-tech/schema";
import { Col, Row, Select, Space, Typography } from "antd";
import React from "react";
import { NumberFormatSelect } from "../NumberFormatSelect";
import type { BaseChartConfigProps } from "./configTypes";
import { FieldRow } from "./FieldSelect";

const { Text } = Typography;
const { Option } = Select;

const BOX_TYPES = Object.values(BoxChartTypeSchema.enum);

export const BoxChartConfig: React.FC<
   BaseChartConfigProps<BoxChartConfigType>
> = ({ config, availableColumns, onChange, readonly = false }) => {
   const { t } = useTranslation("chart");

   return (
      <Space orientation="vertical" style={{ width: "100%" }} size="small">
         <Text type="secondary">{t("descriptions.box")}</Text>

         <FieldRow
            label={t("config.category")}
            required
            value={config.xField}
            availableColumns={availableColumns}
            onChange={(value) => onChange({ xField: value })}
            disabled={readonly}
            placeholder={t("config.selectCategoryField")}
         />

         <FieldRow
            label={t("config.value")}
            required
            value={config.yField}
            availableColumns={availableColumns}
            onChange={(value) => onChange({ yField: value })}
            disabled={readonly}
            placeholder={t("config.selectValueField")}
         />

         <FieldRow
            label={t("config.series")}
            value={config.colorField}
            availableColumns={availableColumns}
            onChange={(value) =>
               onChange({ colorField: value === "" ? undefined : value })
            }
            disabled={readonly}
            placeholder={t("config.selectGroupingField")}
            allowClear
            includeNone
         />

         <Row align="middle" gutter={[8, 0]}>
            <Col span={8}>
               <Text strong>{t("config.boxType")}</Text>
            </Col>
            <Col span={16}>
               <Select
                  value={config.boxType || "box"}
                  onChange={(value: BoxChartConfigType["boxType"]) =>
                     onChange({ boxType: value || "box" })
                  }
                  style={{ width: "100%" }}
                  disabled={readonly}
               >
                  {BOX_TYPES.map((boxType) => (
                     <Option key={boxType} value={boxType}>
                        {boxType === "box"
                           ? t("config.rawData")
                           : t("config.preprocessed")}
                     </Option>
                  ))}
               </Select>
            </Col>
         </Row>

         <NumberFormatSelect
            value={config.numberFormat}
            onChange={(value) => onChange({ numberFormat: value })}
            disabled={readonly}
         />
      </Space>
   );
};
