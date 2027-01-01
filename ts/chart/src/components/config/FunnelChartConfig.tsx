import { useTranslation } from "@kontext-tech/i18n";
import type { FunnelChartConfig as FunnelChartConfigType } from "@kontext-tech/schema";
import { Col, Row, Space, Switch, Typography } from "antd";
import React from "react";
import { NumberFormatSelect } from "../NumberFormatSelect";
import type { BaseChartConfigProps } from "./configTypes";
import { FieldRow } from "./FieldSelect";

const { Text } = Typography;

/**
 * Funnel Chart Configuration Component
 */
export const FunnelChartConfig: React.FC<
   BaseChartConfigProps<FunnelChartConfigType>
> = ({ config, availableColumns, onChange, readonly = false }) => {
   const { t } = useTranslation("chart");

   return (
      <Space orientation="vertical" style={{ width: "100%" }} size="small">
         <Text type="secondary">{t("descriptions.funnel")}</Text>
         {/* X Field - Stage/Category field */}
         <FieldRow
            label={t("config.category")}
            required
            value={config.xField as string}
            availableColumns={availableColumns}
            onChange={(value) => onChange({ xField: value })}
            disabled={readonly}
            placeholder={t("config.selectCategoryField")}
         />
         {/* Y Field - Value field */}
         <FieldRow
            label={t("config.valueField")}
            required
            value={config.yField as string}
            availableColumns={availableColumns}
            onChange={(value) => onChange({ yField: value })}
            disabled={readonly}
            placeholder={t("config.selectValueField")}
         />
         {/* Compare Field (Optional) */}
         <FieldRow
            label={t("config.compareField")}
            value={config.compareField as string}
            availableColumns={availableColumns}
            onChange={(value) =>
               onChange({
                  compareField: value === "" ? undefined : value
               })
            }
            disabled={readonly}
            placeholder={t("config.selectCompareFieldOptional")}
            allowClear
            includeNone
         />
         {/* Series Field (Optional) */}
         <FieldRow
            label={t("config.seriesField")}
            value={config.seriesField as string}
            availableColumns={availableColumns}
            onChange={(value) =>
               onChange({ seriesField: value === "" ? undefined : value })
            }
            disabled={readonly}
            placeholder={t("config.selectSeriesFieldOptional")}
            allowClear
            includeNone
         />
         {/* Is Transposed (Optional) */}
         <Row align="middle" gutter={[8, 0]}>
            <Col span={8}>
               <Text strong>{t("config.transpose")}</Text>
            </Col>
            <Col span={16}>
               <Switch
                  checked={config.isTransposed ?? false}
                  onChange={(checked: boolean) =>
                     onChange({ isTransposed: checked })
                  }
                  disabled={readonly}
               />
               <Text type="secondary" style={{ marginLeft: 8 }}>
                  {t("config.rotateFunnel")}
               </Text>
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
