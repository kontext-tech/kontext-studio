import { translate, useTranslation } from "@kontext-tech/i18n";
import type { HeatMapConfig as HeatMapConfigType } from "@kontext-tech/schema";
import { MARK_TYPES } from "@kontext-tech/schema";
import { Col, Row, Select, Space, Typography } from "antd";
import React from "react";
import type { BaseChartConfigProps } from "./configTypes";
import { FieldRow } from "./FieldSelect";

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
         <FieldRow
            label={t("config.xAxis")}
            required
            value={config.xField as string}
            availableColumns={availableColumns}
            onChange={(value) => onChange({ xField: value })}
            disabled={readonly}
            placeholder={t("config.selectXField")}
         />

         {/* Y Field */}
         <FieldRow
            label={t("config.yAxis")}
            required
            value={config.yField as string}
            availableColumns={availableColumns}
            onChange={(value) => onChange({ yField: value })}
            disabled={readonly}
            placeholder={t("config.selectYField")}
         />

         {/* Color Field (Required) */}
         <FieldRow
            label={t("config.color")}
            required
            value={config.colorField as string}
            availableColumns={availableColumns}
            onChange={(value) => onChange({ colorField: value })}
            disabled={readonly}
            placeholder={t("config.selectColorField")}
         />

         {/* Size Field (Optional) */}
         <FieldRow
            label={t("config.size")}
            value={config.sizeField as string}
            availableColumns={availableColumns}
            onChange={(value) =>
               onChange({ sizeField: value === "" ? undefined : value })
            }
            disabled={readonly}
            placeholder={t("config.selectSizeFieldOptional")}
            allowClear
            includeNone
         />

         {/* Shape Field (Optional) */}
         <FieldRow
            label={t("config.shape")}
            value={config.shapeField as string}
            availableColumns={availableColumns}
            onChange={(value) =>
               onChange({ shapeField: value === "" ? undefined : value })
            }
            disabled={readonly}
            placeholder={t("config.selectShapeFieldOptional")}
            allowClear
            includeNone
         />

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
