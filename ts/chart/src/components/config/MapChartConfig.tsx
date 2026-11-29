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

const LEVEL_LABELS: Record<MapChartConfigType["levelCode"], string> = {
   ste: "States/Territories (STE)",
   sa4: "SA4",
   sa3: "SA3",
   lga: "Local Government Areas (LGA)"
};

/**
 * Map (choropleth) Chart Configuration Component
 */
export const MapChartConfig: React.FC<
   BaseChartConfigProps<MapChartConfigType>
> = ({ config, availableColumns, onChange, readonly = false }) => {
   return (
      <Space orientation="vertical" style={{ width: "100%" }} size="small">
         <Text type="secondary">
            Maps color geographic regions by a joined value. The region field
            must contain TopoJSON region ids (kv_id). Australia (ABS ASGS) is
            the only boundary set shipped.
         </Text>

         {/* Level */}
         <Row align="middle" gutter={[8, 0]}>
            <Col span={8}>
               <Text strong>
                  Level <Text type="danger">*</Text>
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
                  placeholder="Select admin level"
               >
                  {LEVELS.map((level) => (
                     <Option key={level} value={level}>
                        {LEVEL_LABELS[level]}
                     </Option>
                  ))}
               </Select>
            </Col>
         </Row>

         {/* Region ID Field */}
         <Row align="middle" gutter={[8, 0]}>
            <Col span={8}>
               <Text strong>
                  Region ID <Text type="danger">*</Text>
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
                  placeholder="Select region id field"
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
                  Value <Text type="danger">*</Text>
               </Text>
            </Col>
            <Col span={16}>
               <Select
                  value={config.valueField}
                  onChange={(value: string) => onChange({ valueField: value })}
                  style={{ width: "100%" }}
                  disabled={readonly}
                  placeholder="Select value field"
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
