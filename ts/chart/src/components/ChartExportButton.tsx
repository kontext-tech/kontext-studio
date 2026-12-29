import { DownloadOutlined } from "@kontext-tech/icons";
import { useTranslation } from "@kontext-tech/i18n";
import type { Chart } from "@ant-design/plots";
import type { TabularData } from "@kontext-tech/schema";
import type { MenuProps } from "antd";
import { App, Button, Dropdown } from "antd";
import React from "react";
import {
   downloadChart,
   exportDataToCSV,
   exportDataToJSON,
   type ExportFormat
} from "../utils/chartExport";

export interface ChartExportButtonProps {
   /** Chart instance from onReady callback */
   chartInstance: Chart | null;
   /** Chart data for CSV/JSON export */
   data?: TabularData;
   /** Custom filename (without extension) */
   filename?: string;
   /** Button size */
   size?: "small" | "middle" | "large";
   /** Show button text or icon only */
   showText?: boolean;
   /** Disabled state */
   disabled?: boolean;
}

/**
 * Chart Export Button Component
 * Provides a dropdown menu with export options for charts
 *
 * @example
 * ```tsx
 * const MyChart = () => {
 *   const [chartInstance, setChartInstance] = useState<Chart | null>(null);
 *
 *   return (
 *     <>
 *       <Line
 *         {...config}
 *         onReady={(plot) => setChartInstance(plot)}
 *       />
 *       <ChartExportButton
 *         chartInstance={chartInstance}
 *         data={config.data}
 *         filename="sales-chart"
 *       />
 *     </>
 *   );
 * };
 * ```
 */
export const ChartExportButton: React.FC<ChartExportButtonProps> = ({
   chartInstance,
   data,
   filename = "chart",
   size = "middle",
   showText = true,
   disabled = false
}) => {
   const { message } = App.useApp();
   const { t } = useTranslation("chart");

   const handleExport = async (format: ExportFormat | "csv" | "json") => {
      try {
         if (format === "csv") {
            if (!data || data.length === 0) {
               message.warning(t("export.noData"));
               return;
            }
            exportDataToCSV(data, filename);
            message.success(t("export.exportedCsv"));
         } else if (format === "json") {
            if (!data || data.length === 0) {
               message.warning(t("export.noData"));
               return;
            }
            exportDataToJSON(data, filename);
            message.success(t("export.exportedJson"));
         } else {
            if (!chartInstance) {
               message.error(t("export.chartNotReady"));
               return;
            }
            await downloadChart(chartInstance, { format, filename });
            message.success(
               t("export.exportedAs", { format: format.toUpperCase() })
            );
         }
      } catch (error) {
         console.error("Export failed:", error);
         message.error(
            t("export.failed", {
               message:
                  error instanceof Error
                     ? error.message
                     : t("factory.unknownError")
            })
         );
      }
   };

   const menuItems: MenuProps["items"] = [
      {
         key: "image",
         type: "group",
         label: t("export.exportAsImage"),
         children: [
            {
               key: "png",
               label: t("export.pngImage"),
               onClick: () => handleExport("png"),
               disabled: !chartInstance
            }
         ]
      },
      {
         type: "divider"
      },
      {
         key: "data",
         type: "group",
         label: t("export.exportData"),
         children: [
            {
               key: "csv",
               label: t("export.csvFile"),
               onClick: () => handleExport("csv"),
               disabled: !data || data.length === 0
            },
            {
               key: "json",
               label: t("export.jsonFile"),
               onClick: () => handleExport("json"),
               disabled: !data || data.length === 0
            }
         ]
      }
   ];

   return (
      <Dropdown
         menu={{ items: menuItems }}
         placement="bottomRight"
         disabled={disabled}
      >
         <Button
            type="text"
            icon={<DownloadOutlined />}
            size={size}
            disabled={disabled}
         >
            {showText && t("export.button")}
         </Button>
      </Dropdown>
   );
};
