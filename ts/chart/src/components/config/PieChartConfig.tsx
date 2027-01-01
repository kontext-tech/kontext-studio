import { useTranslation } from "@kontext-tech/i18n";
import type {
   AggregateMethod,
   PieChartConfig as PieChartConfigType
} from "@kontext-tech/schema";
import { Col, Row, Select, Space, Typography } from "antd";
import React from "react";
import type { BaseChartConfigProps } from "./configTypes";
import { FieldRow } from "./FieldSelect";

const { Text } = Typography;
const { Option } = Select;

/**
 * Pie Chart Configuration Component
 */
export const PieChartConfig: React.FC<
   BaseChartConfigProps<PieChartConfigType>
> = ({ config, availableColumns, onChange, readonly = false }) => {
   const { t } = useTranslation("chart");

   return (
      <Space orientation="vertical" style={{ width: "100%" }} size="small">
         <Text type="secondary">{t("descriptions.pie")}</Text>

         {/* Angle Field (angleField) - Value field */}
         <FieldRow
            label={t("config.valueField")}
            required
            value={config.angleField as string}
            availableColumns={availableColumns}
            onChange={(value) =>
               onChange({
                  angleField: value,
                  // Default to sum for pie
                  aggregate: (config.aggregate || "sum") as AggregateMethod
               })
            }
            disabled={readonly}
            placeholder={t("config.selectValueFieldExample")}
         />

         {/* Aggregation Method */}
         <Row align="middle" gutter={[8, 0]}>
            <Col span={8}>
               <Text strong>{t("config.aggregation")}</Text>
            </Col>
            <Col span={16}>
               <Select
                  value={config.aggregate || "sum"}
                  onChange={(value: string) =>
                     onChange({ aggregate: value as AggregateMethod })
                  }
                  style={{ width: "100%" }}
                  disabled={readonly}
               >
                  <Option value="sum">{t("config.sum")}</Option>
                  <Option value="avg">{t("config.average")}</Option>
                  <Option value="count">{t("config.count")}</Option>
                  <Option value="max">{t("config.maximum")}</Option>
                  <Option value="min">{t("config.minimum")}</Option>
                  <Option value="none">{t("config.noneRawData")}</Option>
               </Select>
            </Col>
         </Row>

         {/* Color Field (colorField) - Category field */}
         <FieldRow
            label={t("config.category")}
            required
            value={config.colorField as string}
            availableColumns={availableColumns}
            onChange={(value) => {
               if (value === config.angleField) {
                  return;
               }
               onChange({ colorField: value });
            }}
            disabled={readonly}
            placeholder={t("config.selectCategoryFieldExample")}
            disabledValues={[config.angleField as string]}
         />
      </Space>
   );
};
