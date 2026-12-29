import { translate, useTranslation } from "@kontext-tech/i18n";
import type { HeatMapConfig as HeatMapConfigType } from "@kontext-tech/schema";
import { MARK_TYPES } from "@kontext-tech/schema";
import { Col, Row, Select, Space, Typography } from "antd";
import React from "react";
import type { BaseChartConfigProps } from "./configTypes";

const { Text } = Typography;
const { Option } = Select;

/**
 * Format mark type for display
 */
const formatMarkType = (markType: string): string => {
   const knownKeys: Record<string, string> = {
      auto: "markTypes.auto",
      lineX: "markTypes.lineX",
      lineY: "markTypes.lineY",
      rangeX: "markTypes.rangeX",
      rangeY: "markTypes.rangeY",
      wordCloud: "markTypes.wordCloud",
      forceGraph: "markTypes.forceGraph"
   };
   const key = knownKeys[markType];
   if (key) {
      return translate("chart", key);
   }
   // Convert camelCase to Title Case
   return markType
      .replace(/([A-Z])/g, " $1")
      .replace(/^./, (str) => str.toUpperCase())
      .trim();
};

/**
 * Heat Map Chart Configuration Component
 */
export const HeatMapChartConfig: React.FC<
   BaseChartConfigProps<HeatMapConfigType>
> = ({ config, availableColumns, onChange, readonly = false }) => {
   const { t } = useTranslation("chart");

   return (
      <Space orientation="vertical" style={{ width: "100%" }} size="small">
         <Text type="secondary">{t("descriptions.heatmap")}</Text>

         {/* X Field */}
         <Row align="middle" gutter={[8, 0]}>
            <Col span={8}>
               <Text strong>
                  {t("config.xAxis")} <Text type="danger">*</Text>
               </Text>
            </Col>
            <Col span={16}>
               <Select
                  value={config.xField as string}
                  onChange={(value: string) => onChange({ xField: value })}
                  style={{ width: "100%" }}
                  disabled={readonly}
                  placeholder={t("config.selectXField")}
               >
                  {availableColumns.map((col) => (
                     <Option key={col.name} value={col.name}>
                        {col.name} ({col.type})
                     </Option>
                  ))}
               </Select>
            </Col>
         </Row>

         {/* Y Field */}
         <Row align="middle" gutter={[8, 0]}>
            <Col span={8}>
               <Text strong>
                  {t("config.yAxis")} <Text type="danger">*</Text>
               </Text>
            </Col>
            <Col span={16}>
               <Select
                  value={config.yField as string}
                  onChange={(value: string) => onChange({ yField: value })}
                  style={{ width: "100%" }}
                  disabled={readonly}
                  placeholder={t("config.selectYField")}
               >
                  {availableColumns.map((col) => (
                     <Option key={col.name} value={col.name}>
                        {col.name} ({col.type})
                     </Option>
                  ))}
               </Select>
            </Col>
         </Row>

         {/* Color Field (Required) */}
         <Row align="middle" gutter={[8, 0]}>
            <Col span={8}>
               <Text strong>
                  {t("config.color")} <Text type="danger">*</Text>
               </Text>
            </Col>
            <Col span={16}>
               <Select
                  value={config.colorField as string}
                  onChange={(value: string) => onChange({ colorField: value })}
                  style={{ width: "100%" }}
                  disabled={readonly}
                  placeholder={t("config.selectColorField")}
               >
                  {availableColumns.map((col) => (
                     <Option key={col.name} value={col.name}>
                        {col.name} ({col.type})
                     </Option>
                  ))}
               </Select>
            </Col>
         </Row>

         {/* Size Field (Optional) */}
         <Row align="middle" gutter={[8, 0]}>
            <Col span={8}>
               <Text strong>{t("config.size")}</Text>
            </Col>
            <Col span={16}>
               <Select
                  value={config.sizeField as string}
                  onChange={(value?: string) =>
                     onChange({ sizeField: value === "" ? undefined : value })
                  }
                  style={{ width: "100%" }}
                  disabled={readonly}
                  placeholder={t("config.selectSizeFieldOptional")}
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

         {/* Shape Field (Optional) */}
         <Row align="middle" gutter={[8, 0]}>
            <Col span={8}>
               <Text strong>{t("config.shape")}</Text>
            </Col>
            <Col span={16}>
               <Select
                  value={config.shapeField as string}
                  onChange={(value?: string) =>
                     onChange({ shapeField: value === "" ? undefined : value })
                  }
                  style={{ width: "100%" }}
                  disabled={readonly}
                  placeholder={t("config.selectShapeFieldOptional")}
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

         {/* Mark Type (Optional) */}
         <Row align="middle" gutter={[8, 0]}>
            <Col span={8}>
               <Text strong>{t("config.markType")}</Text>
            </Col>
            <Col span={16}>
               <Select
                  value={config.mark}
                  onChange={(value?: string) =>
                     onChange({
                        mark:
                           value === ""
                              ? undefined
                              : (value as HeatMapConfigType["mark"])
                     })
                  }
                  style={{ width: "100%" }}
                  disabled={readonly}
                  placeholder={t("config.selectMarkTypeOptional")}
                  allowClear
               >
                  <Option value="">{t("config.auto")}</Option>
                  {MARK_TYPES.filter((type) => type !== "auto").map(
                     (markType) => (
                        <Option key={markType} value={markType}>
                           {formatMarkType(markType)}
                        </Option>
                     )
                  )}
               </Select>
            </Col>
         </Row>
      </Space>
   );
};
