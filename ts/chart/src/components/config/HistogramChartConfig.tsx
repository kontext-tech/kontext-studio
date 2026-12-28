import { useTranslation } from "@kontext-tech/i18n";
import type { HistogramChartConfig as HistogramChartConfigType } from "@kontext-tech/schema";
import { Col, InputNumber, Row, Select, Space, Typography } from "antd";
import React from "react";
import { NumberFormatSelect } from "../NumberFormatSelect";
import type { BaseChartConfigProps } from "./configTypes";

const { Text } = Typography;
const { Option } = Select;

export const HistogramChartConfig: React.FC<
   BaseChartConfigProps<HistogramChartConfigType>
> = ({ config, availableColumns, onChange, readonly = false }) => {
   const { t } = useTranslation("chart");

   return (
      <Space orientation="vertical" style={{ width: "100%" }} size="small">
         <Text type="secondary">{t("descriptions.histogram")}</Text>

         <Row align="middle" gutter={[8, 0]}>
            <Col span={8}>
               <Text strong>
                  {t("config.binField")} <Text type="danger">*</Text>
               </Text>
            </Col>
            <Col span={16}>
               <Select
                  value={config.binField}
                  onChange={(value: string) => onChange({ binField: value })}
                  style={{ width: "100%" }}
                  disabled={readonly}
                  placeholder={t("config.selectNumericField")}
               >
                  {availableColumns.map((col) => (
                     <Option key={col.name} value={col.name}>
                        {col.name} ({col.type})
                     </Option>
                  ))}
               </Select>
            </Col>
         </Row>

         <Row align="middle" gutter={[8, 0]}>
            <Col span={8}>
               <Text strong>{t("config.series")}</Text>
            </Col>
            <Col span={16}>
               <Select
                  value={config.colorField}
                  onChange={(value?: string) =>
                     onChange({ colorField: value === "" ? undefined : value })
                  }
                  style={{ width: "100%" }}
                  disabled={readonly}
                  placeholder={t("config.selectGroupingField")}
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

         <Row align="middle" gutter={[8, 0]}>
            <Col span={8}>
               <Text strong>{t("config.binWidth")}</Text>
            </Col>
            <Col span={16}>
               <InputNumber
                  value={config.binWidth}
                  onChange={(value) =>
                     onChange({
                        binWidth: typeof value === "number" ? value : undefined
                     })
                  }
                  style={{ width: "100%" }}
                  min={0}
                  step={1}
                  disabled={readonly}
                  placeholder={t("config.optionalBinWidth")}
               />
            </Col>
         </Row>

         <Row align="middle" gutter={[8, 0]}>
            <Col span={8}>
               <Text strong>{t("config.binCount")}</Text>
            </Col>
            <Col span={16}>
               <InputNumber
                  value={config.binNumber}
                  onChange={(value) =>
                     onChange({
                        binNumber:
                           typeof value === "number"
                              ? Math.trunc(value)
                              : undefined
                     })
                  }
                  style={{ width: "100%" }}
                  min={1}
                  step={1}
                  disabled={readonly}
                  placeholder={t("config.optionalBinCount")}
               />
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
