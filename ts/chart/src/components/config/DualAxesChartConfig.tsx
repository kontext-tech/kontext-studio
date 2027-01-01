import { useTranslation } from "@kontext-tech/i18n";
import type {
   AggregateMethod,
   DualAxesChartConfig as DualAxesChartConfigType,
   DualAxesChartType
} from "@kontext-tech/schema";
import { Col, Row, Select, Space, Switch, Typography } from "antd";
import React from "react";
import { NumberFormatSelect } from "../NumberFormatSelect";
import type { BaseChartConfigProps } from "./configTypes";
import { FieldRow, FieldSelect } from "./FieldSelect";

const { Text } = Typography;
const { Option } = Select;

/**
 * Dual Axes Chart Configuration Component
 * Uses flattened structure for easier UI management
 */
export const DualAxesChartConfig: React.FC<
   BaseChartConfigProps<DualAxesChartConfigType>
> = ({ config, availableColumns, onChange, readonly = false }) => {
   const { t } = useTranslation("chart");

   return (
      <Space orientation="vertical" style={{ width: "100%" }} size="small">
         <Text type="secondary">{t("descriptions.dualAxes")}</Text>
         {/* X Field */}
         <FieldRow
            label={t("config.xAxis")}
            required
            value={config.xField}
            availableColumns={availableColumns}
            onChange={(value) => onChange({ xField: value })}
            disabled={readonly}
            placeholder={t("config.selectXField")}
         />
         {/* Left Y Field */}
         <Row align="middle" gutter={[8, 0]}>
            <Col span={8}>
               <Text strong>
                  {t("config.leftYAxis")} <Text type="danger">*</Text>
               </Text>
            </Col>
            <Col span={16}>
               <Space
                  orientation="vertical"
                  style={{ width: "100%" }}
                  size="small"
               >
                  <FieldSelect
                     value={config.leftYField}
                     availableColumns={availableColumns}
                     onChange={(value) =>
                        onChange({
                           leftYField: value === "" ? undefined : value,
                           // Default to sum if not set
                           leftAggregate: (config.leftAggregate ||
                              "sum") as AggregateMethod
                        })
                     }
                     disabled={readonly}
                     placeholder={t("config.selectLeftYField")}
                     allowClear
                  />
                  <Select
                     value={config.leftAggregate || "sum"}
                     onChange={(value: string) =>
                        onChange({ leftAggregate: value as AggregateMethod })
                     }
                     style={{ width: "100%" }}
                     disabled={readonly}
                     placeholder={t("config.selectLeftAggregation")}
                  >
                     <Option value="sum">{t("config.sum")}</Option>
                     <Option value="avg">{t("config.average")}</Option>
                     <Option value="count">{t("config.count")}</Option>
                     <Option value="max">{t("config.maximum")}</Option>
                     <Option value="min">{t("config.minimum")}</Option>
                     <Option value="none">{t("config.none")}</Option>
                  </Select>
                  <Select
                     value={config.leftChartType || "interval"}
                     onChange={(value: DualAxesChartType) =>
                        onChange({ leftChartType: value })
                     }
                     style={{ width: "100%" }}
                     disabled={readonly}
                  >
                     <Option value="interval">{t("config.barColumn")}</Option>
                     <Option value="line">{t("config.line")}</Option>
                     <Option value="area">{t("config.area")}</Option>
                  </Select>
               </Space>
            </Col>
         </Row>
         {/* Left Color Field */}
         <FieldRow
            label={t("config.leftSeriesColor")}
            value={config.leftColorField}
            availableColumns={availableColumns}
            onChange={(value) =>
               onChange({
                  leftColorField: value === "" ? undefined : value
               })
            }
            disabled={readonly}
            placeholder={t("config.selectLeftColorFieldOptional")}
            allowClear
            includeNone
         />
         {/* Left Stack Toggle */}
         <Row align="middle" gutter={[8, 0]}>
            <Col span={8}>
               <Text strong>{t("config.leftStack")}</Text>
            </Col>
            <Col span={16}>
               <Space align="center">
                  <Switch
                     checked={config.leftStack === true}
                     onChange={(checked: boolean) =>
                        onChange({ leftStack: checked ? true : false })
                     }
                     disabled={
                        readonly ||
                        (config.leftChartType !== "interval" &&
                           config.leftChartType !== "area")
                     }
                  />
                  <Text type="secondary" style={{ fontSize: "12px" }}>
                     {t("config.stackLeftHelp")}
                  </Text>
               </Space>
            </Col>
         </Row>
         {/* Right Y Field */}
         <Row align="middle" gutter={[8, 0]}>
            <Col span={8}>
               <Text strong>
                  {t("config.rightYAxis")} <Text type="danger">*</Text>
               </Text>
            </Col>
            <Col span={16}>
               <Space
                  orientation="vertical"
                  style={{ width: "100%" }}
                  size="small"
               >
                  <FieldSelect
                     value={config.rightYField}
                     availableColumns={availableColumns}
                     onChange={(value) =>
                        onChange({
                           rightYField: value === "" ? undefined : value,
                           // Default to sum if not set
                           rightAggregate: (config.rightAggregate ||
                              "sum") as AggregateMethod
                        })
                     }
                     disabled={readonly}
                     placeholder={t("config.selectRightYField")}
                     allowClear
                  />
                  <Select
                     value={config.rightAggregate || "sum"}
                     onChange={(value: string) =>
                        onChange({ rightAggregate: value as AggregateMethod })
                     }
                     style={{ width: "100%" }}
                     disabled={readonly}
                     placeholder={t("config.selectRightAggregation")}
                  >
                     <Option value="sum">{t("config.sum")}</Option>
                     <Option value="avg">{t("config.average")}</Option>
                     <Option value="count">{t("config.count")}</Option>
                     <Option value="max">{t("config.maximum")}</Option>
                     <Option value="min">{t("config.minimum")}</Option>
                     <Option value="none">{t("config.none")}</Option>
                  </Select>
                  <Select
                     value={config.rightChartType || "line"}
                     onChange={(value: DualAxesChartType) =>
                        onChange({ rightChartType: value })
                     }
                     style={{ width: "100%" }}
                     disabled={readonly}
                  >
                     <Option value="line">{t("config.line")}</Option>
                     <Option value="area">{t("config.area")}</Option>
                     <Option value="interval">{t("config.barColumn")}</Option>
                  </Select>
               </Space>
            </Col>
         </Row>
         {/* Right Color Field */}
         <FieldRow
            label={t("config.rightSeriesColor")}
            value={config.rightColorField}
            availableColumns={availableColumns}
            onChange={(value) =>
               onChange({
                  rightColorField: value === "" ? undefined : value
               })
            }
            disabled={readonly}
            placeholder={t("config.selectRightColorFieldOptional")}
            allowClear
            includeNone
         />
         {/* Right Stack Toggle */}
         <Row align="middle" gutter={[8, 0]}>
            <Col span={8}>
               <Text strong>{t("config.rightStack")}</Text>
            </Col>
            <Col span={16}>
               <Space align="center">
                  <Switch
                     checked={config.rightStack === true}
                     onChange={(checked: boolean) =>
                        onChange({ rightStack: checked ? true : false })
                     }
                     disabled={
                        readonly ||
                        (config.rightChartType !== "interval" &&
                           config.rightChartType !== "area")
                     }
                  />
                  <Text type="secondary" style={{ fontSize: "12px" }}>
                     {t("config.stackRightHelp")}
                  </Text>
               </Space>
            </Col>
         </Row>
         {/* Number Format */}
         <NumberFormatSelect
            value={config.numberFormat}
            onChange={(value) => onChange({ numberFormat: value })}
            disabled={readonly}
         />{" "}
      </Space>
   );
};
