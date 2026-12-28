import { useTranslation } from "@kontext-tech/i18n";
import type { MapChartConfig as MapChartConfigType } from "@kontext-tech/schema";
import { Col, Row, Select, Space, Typography } from "antd";
import React from "react";
import { NumberFormatSelect } from "../NumberFormatSelect";
import type { BaseChartConfigProps } from "./configTypes";

const { Text } = Typography;
const { Option } = Select;

const LEVELS: Array<MapChartConfigType["levelCode"]> = [
   "ste",
   "sa4",
   "sa3",
   "lga"
];

const LEVEL_LABEL_KEYS: Record<MapChartConfigType["levelCode"], string> = {
   ste: "map.levelSte",
   sa4: "map.levelSa4",
   sa3: "map.levelSa3",
   lga: "map.levelLga"
};

/**
 * Map (choropleth) Chart Configuration Component
 */
export const MapChartConfig: React.FC<
   BaseChartConfigProps<MapChartConfigType>
> = ({ config, availableColumns, onChange, readonly = false }) => {
   const { t } = useTranslation("chart");

   return (
      <Space orientation="vertical" style={{ width: "100%" }} size="small">
         <Text type="secondary">{t("descriptions.map")}</Text>

         {/* Level */}
         <Row align="middle" gutter={[8, 0]}>
            <Col span={8}>
               <Text strong>
                  {t("config.level")} <Text type="danger">*</Text>
               </Text>
            </Col>
            <Col span={16}>
               <Select
                  value={config.levelCode}
                  onChange={(value: MapChartConfigType["levelCode"]) =>
                     onChange({ levelCode: value })
                  }
                  style={{ width: "100%" }}
                  disabled={readonly}
                  placeholder={t("config.selectAdminLevel")}
               >
                  {LEVELS.map((level) => (
                     <Option key={level} value={level}>
                        {t(LEVEL_LABEL_KEYS[level])}
                     </Option>
                  ))}
               </Select>
            </Col>
         </Row>

         {/* Region ID Field */}
         <Row align="middle" gutter={[8, 0]}>
            <Col span={8}>
               <Text strong>
                  {t("config.regionId")} <Text type="danger">*</Text>
               </Text>
            </Col>
            <Col span={16}>
               <Select
                  value={config.regionIdField}
                  onChange={(value: string) =>
                     onChange({ regionIdField: value })
                  }
                  style={{ width: "100%" }}
                  disabled={readonly}
                  placeholder={t("config.selectRegionIdField")}
               >
                  {availableColumns.map((col) => (
                     <Option key={col.name} value={col.name}>
                        {col.name} ({col.type})
                     </Option>
                  ))}
               </Select>
            </Col>
         </Row>

         {/* Value Field */}
         <Row align="middle" gutter={[8, 0]}>
            <Col span={8}>
               <Text strong>
                  {t("config.value")} <Text type="danger">*</Text>
               </Text>
            </Col>
            <Col span={16}>
               <Select
                  value={config.valueField}
                  onChange={(value: string) => onChange({ valueField: value })}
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

         {/* Number Format */}
         <NumberFormatSelect
            value={config.numberFormat}
            onChange={(value) => onChange({ numberFormat: value })}
            disabled={readonly}
         />
      </Space>
   );
};
