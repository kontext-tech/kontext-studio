import { useTranslation } from "@kontext-tech/i18n";
import type {
   AggregateMethod,
   PieChartConfig as PieChartConfigType
} from "@kontext-tech/schema";
import { Col, Row, Select, Space, Typography } from "antd";
import React from "react";
import type { BaseChartConfigProps } from "./configTypes";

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
         <Row align="middle" gutter={[8, 0]}>
            <Col span={8}>
               <Text strong>
                  {t("config.valueField")} <Text type="danger">*</Text>
               </Text>
            </Col>
            <Col span={16}>
               <Select
                  value={config.angleField as string}
                  onChange={(value: string) =>
                     onChange({
                        angleField: value,
                        // Default to sum for pie
                        aggregate: (config.aggregate ||
                           "sum") as AggregateMethod
                     })
                  }
                  style={{ width: "100%" }}
                  disabled={readonly}
                  placeholder={t("config.selectValueFieldExample")}
               >
                  {availableColumns.map((col) => (
                     <Option key={col.name} value={col.name}>
                        {col.name} ({col.type})
                     </Option>
                  ))}
               </Select>
            </Col>
         </Row>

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
         <Row align="middle" gutter={[8, 0]}>
            <Col span={8}>
               <Text strong>
                  {t("config.category")} <Text type="danger">*</Text>
               </Text>
            </Col>
            <Col span={16}>
               <Select
                  value={config.colorField as string}
                  onChange={(value: string) => {
                     if (value === config.angleField) {
                        return;
                     }
                     onChange({ colorField: value });
                  }}
                  style={{ width: "100%" }}
                  disabled={readonly}
                  placeholder={t("config.selectCategoryFieldExample")}
               >
                  {availableColumns.map((col) => (
                     <Option
                        key={col.name}
                        value={col.name}
                        disabled={col.name === config.angleField}
                     >
                        {col.name} ({col.type})
                     </Option>
                  ))}
               </Select>
            </Col>
         </Row>
      </Space>
   );
};
