import { useTranslation } from "@kontext-tech/i18n";
import type { ScatterChartConfig as ScatterChartConfigType } from "@kontext-tech/schema";
import { Space, Typography } from "antd";
import React from "react";
import { NumberFormatSelect } from "../NumberFormatSelect";
import type { BaseChartConfigProps } from "./configTypes";
import { FieldRow } from "./FieldSelect";

const { Text } = Typography;

/**
 * Scatter Chart Configuration Component
 */
export const ScatterChartConfig: React.FC<
   BaseChartConfigProps<ScatterChartConfigType>
> = ({ config, availableColumns, onChange, readonly = false }) => {
   const { t } = useTranslation("chart");

   return (
      <Space orientation="vertical" style={{ width: "100%" }} size="small">
         <Text type="secondary">{t("descriptions.scatter")}</Text>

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

         {/* Color Field (Optional) */}
         <FieldRow
            label={t("config.seriesColor")}
            value={config.colorField as string}
            availableColumns={availableColumns}
            onChange={(value) =>
               onChange({ colorField: value === "" ? undefined : value })
            }
            disabled={readonly}
            placeholder={t("config.selectColorFieldOptional")}
            allowClear
            includeNone
         />

         {/* Number Format */}
         <NumberFormatSelect
            value={config.numberFormat}
            onChange={(value) => onChange({ numberFormat: value })}
            disabled={readonly}
         />
      </Space>
   );
};
