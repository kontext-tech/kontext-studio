import { useTranslation } from "@kontext-tech/i18n";
import type {
   AggregateMethod,
   AreaChartConfig,
   BarChartConfig,
   ColumnChartConfig,
   LineChartConfig
} from "@kontext-tech/schema";
import { Col, Row, Select, Space, Switch, Typography } from "antd";
import type { Field } from "../../types";
import { NumberFormatSelect } from "../NumberFormatSelect";
import { FieldRow } from "./FieldSelect";

const { Text } = Typography;
const { Option } = Select;

type CartesianConfig =
   AreaChartConfig | BarChartConfig | ColumnChartConfig | LineChartConfig;

type CartesianToggleFields = CartesianConfig & {
   stack?: boolean;
   group?: boolean;
};

export interface CartesianChartConfigProps<T extends CartesianConfig> {
   config: T;
   availableColumns: Field[];
   onChange: (updates: Partial<T>) => void;
   readonly?: boolean;
}

export interface CartesianChartConfigOptions {
   descriptionKey: string;
   axisLabels?: "category" | "axis";
   colorLabelKey?: string;
   aggregateDefault?: AggregateMethod;
   aggregateOrder?: "sumFirst" | "noneFirst";
   aggregateOnYChange?: boolean;
   showStack?: boolean;
   showGroup?: boolean;
}

const AGGREGATE_OPTIONS: Array<[AggregateMethod, string]> = [
   ["sum", "config.sum"],
   ["avg", "config.average"],
   ["count", "config.count"],
   ["max", "config.maximum"],
   ["min", "config.minimum"],
   ["none", "config.noneRawData"]
];

/**
 * Shared configuration form for single-axis Cartesian charts (bar, column,
 * area, line). Each chart type passes its labels, defaults, and toggles.
 */
export function CartesianChartConfig<T extends CartesianConfig>({
   config,
   availableColumns,
   onChange,
   readonly = false,
   descriptionKey,
   axisLabels = "category",
   colorLabelKey = "config.seriesColor",
   aggregateDefault = "sum",
   aggregateOrder = "sumFirst",
   aggregateOnYChange = true,
   showStack = false,
   showGroup = false
}: CartesianChartConfigProps<T> & CartesianChartConfigOptions) {
   const { t } = useTranslation("chart");
   const toggles = config as CartesianToggleFields;
   const update = (changes: Partial<CartesianConfig>) =>
      onChange(changes as Partial<T>);
   const aggregateOptions =
      aggregateOrder === "noneFirst"
         ? [
              AGGREGATE_OPTIONS[AGGREGATE_OPTIONS.length - 1],
              ...AGGREGATE_OPTIONS.slice(0, -1)
           ]
         : AGGREGATE_OPTIONS;
   const xLabel =
      axisLabels === "axis" ? t("config.xAxis") : t("config.category");
   const yLabel = axisLabels === "axis" ? t("config.yAxis") : t("config.value");

   return (
      <Space orientation="vertical" style={{ width: "100%" }} size="small">
         <Text type="secondary">{t(descriptionKey)}</Text>

         {/* X Field */}
         <FieldRow
            label={xLabel}
            required
            value={config.xField as string}
            availableColumns={availableColumns}
            onChange={(value) => update({ xField: value })}
            disabled={readonly}
            placeholder={t(
               axisLabels === "axis"
                  ? "config.selectXField"
                  : "config.selectCategoryField"
            )}
         />

         {/* Y Field */}
         <FieldRow
            label={yLabel}
            required
            value={config.yField as string}
            availableColumns={availableColumns}
            onChange={(value) =>
               update(
                  aggregateOnYChange
                     ? {
                          yField: value,
                          aggregate: config.aggregate || aggregateDefault
                       }
                     : { yField: value }
               )
            }
            disabled={readonly}
            placeholder={t(
               axisLabels === "axis"
                  ? "config.selectYField"
                  : "config.selectValueField"
            )}
         />

         {/* Aggregation Method */}
         <Row align="middle" gutter={[8, 0]}>
            <Col span={8}>
               <Text strong>{t("config.aggregation")}</Text>
            </Col>
            <Col span={16}>
               <Select
                  value={config.aggregate || aggregateDefault}
                  onChange={(value: string) =>
                     update({ aggregate: value as AggregateMethod })
                  }
                  style={{ width: "100%" }}
                  disabled={readonly}
               >
                  {aggregateOptions.map(([value, labelKey]) => (
                     <Option key={value} value={value}>
                        {t(labelKey)}
                     </Option>
                  ))}
               </Select>
            </Col>
         </Row>

         {/* Color Field (Optional) */}
         <FieldRow
            label={t(colorLabelKey)}
            value={config.colorField as string}
            availableColumns={availableColumns}
            onChange={(value) =>
               update({ colorField: value === "" ? undefined : value })
            }
            disabled={readonly}
            placeholder={t("config.selectColorFieldOptional")}
            allowClear
            includeNone
         />

         {showStack && (
            <Row align="middle" gutter={[8, 0]}>
               <Col span={8}>
                  <Text strong>{t("config.stackSeries")}</Text>
               </Col>
               <Col span={16}>
                  <Space align="center">
                     <Switch
                        checked={toggles.stack === true}
                        onChange={(checked: boolean) =>
                           update({ stack: checked ? true : false })
                        }
                        disabled={readonly}
                     />
                     <Text type="secondary" style={{ fontSize: "12px" }}>
                        {t("config.stackSeriesHelp")}
                     </Text>
                  </Space>
               </Col>
            </Row>
         )}

         {showGroup && (
            <Row align="middle" gutter={[8, 0]}>
               <Col span={8}>
                  <Text strong>{t("config.groupSeries")}</Text>
               </Col>
               <Col span={16}>
                  <Space align="center">
                     <Switch
                        checked={toggles.group === true}
                        onChange={(checked: boolean) =>
                           update({ group: checked })
                        }
                        disabled={readonly}
                     />
                     <Text type="secondary" style={{ fontSize: "12px" }}>
                        {t("config.displaySeriesSideBySide")}
                     </Text>
                  </Space>
               </Col>
            </Row>
         )}

         {/* Number Format */}
         <NumberFormatSelect
            value={config.numberFormat}
            onChange={(value) => update({ numberFormat: value })}
            disabled={readonly}
         />
      </Space>
   );
}
