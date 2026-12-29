import { useTranslation } from "@kontext-tech/i18n";
import type {
   AggregateMethod,
   ColumnChartConfig as ColumnChartConfigType
} from "@kontext-tech/schema";
import { Col, Row, Select, Space, Switch, Typography } from "antd";
import React from "react";
import { NumberFormatSelect } from "../NumberFormatSelect";
import type { BaseChartConfigProps } from "./configTypes";

const { Text } = Typography;
const { Option } = Select;

/**
 * Column Chart Configuration Component
 */
export const ColumnChartConfig: React.FC<
   BaseChartConfigProps<ColumnChartConfigType>
> = ({ config, availableColumns, onChange, readonly = false }) => {
   const { t } = useTranslation("chart");

   return (
      <Space orientation="vertical" style={{ width: "100%" }} size="small">
         <Text type="secondary">{t("descriptions.column")}</Text>

         {/* X Field (Category) */}
         <Row align="middle" gutter={[8, 0]}>
            <Col span={8}>
               <Text strong>
                  {t("config.category")} <Text type="danger">*</Text>
               </Text>
            </Col>
            <Col span={16}>
               <Select
                  value={config.xField as string}
                  onChange={(value: string) => onChange({ xField: value })}
                  style={{ width: "100%" }}
                  disabled={readonly}
                  placeholder={t("config.selectCategoryField")}
               >
                  {availableColumns.map((col) => (
                     <Option key={col.name} value={col.name}>
                        {col.name} ({col.type})
                     </Option>
                  ))}
               </Select>
            </Col>
         </Row>

         {/* Y Field (Value) */}
         <Row align="middle" gutter={[8, 0]}>
            <Col span={8}>
               <Text strong>
                  {t("config.value")} <Text type="danger">*</Text>
               </Text>
            </Col>
            <Col span={16}>
               <Select
                  value={config.yField as string}
                  onChange={(value: string) =>
                     onChange({
                        yField: value,
                        // Default to sum if not set
                        aggregate: (config.aggregate ||
                           "sum") as AggregateMethod
                     })
                  }
                  style={{ width: "100%" }}
                  disabled={readonly}
                  placeholder={t("config.selectValueField")}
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

         {/* Color Field (Optional) */}
         <Row align="middle" gutter={[8, 0]}>
            <Col span={8}>
               <Text strong>{t("config.seriesColor")}</Text>
            </Col>
            <Col span={16}>
               <Select
                  value={config.colorField as string}
                  onChange={(value?: string) =>
                     onChange({ colorField: value === "" ? undefined : value })
                  }
                  style={{ width: "100%" }}
                  disabled={readonly}
                  placeholder={t("config.selectColorFieldOptional")}
                  allowClear
               >
                  <Option value="">{t("config.none")}</Option>
                  {availableColumns.map((col) => (
                     <Option key={col.name} value={col.name}>
                        {col.name} ({col.type})
                     </Option>
                  ))}
               </Select>
            </Col>
         </Row>

         {/* Stack Toggle */}
         <Row align="middle" gutter={[8, 0]}>
            <Col span={8}>
               <Text strong>{t("config.stackSeries")}</Text>
            </Col>
            <Col span={16}>
               <Space align="center">
                  <Switch
                     checked={config.stack === true}
                     onChange={(checked: boolean) =>
                        onChange({ stack: checked ? true : false })
                     }
                     disabled={readonly}
                  />
                  <Text type="secondary" style={{ fontSize: "12px" }}>
                     {t("config.stackSeriesHelp")}
                  </Text>
               </Space>
            </Col>
         </Row>

         {/* Group Toggle */}
         <Row align="middle" gutter={[8, 0]}>
            <Col span={8}>
               <Text strong>{t("config.groupSeries")}</Text>
            </Col>
            <Col span={16}>
               <Space align="center">
                  <Switch
                     checked={config.group === true}
                     onChange={(checked: boolean) =>
                        onChange({ group: checked })
                     }
                     disabled={readonly}
                  />
                  <Text type="secondary" style={{ fontSize: "12px" }}>
                     {t("config.displaySeriesSideBySide")}
                  </Text>
               </Space>
            </Col>
         </Row>

         {/* Number Format */}
         <NumberFormatSelect
            value={config.numberFormat}
            onChange={(value) => onChange({ numberFormat: value })}
            disabled={readonly}
         />
      </Space>
   );
};
