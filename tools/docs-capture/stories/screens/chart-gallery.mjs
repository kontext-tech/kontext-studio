import { blockIds } from "../../fixtures/notebooks.mjs";

const charts = [
   ["line", "A **line** chart shows a measure over time; use it for trends."],
   ["bar", "A **bar** chart compares categories with horizontal bars, which stay readable with long labels."],
   ["column", "A **column** chart compares categories vertically."],
   ["area", "An **area** chart emphasizes volume or a running total."],
   ["pie", "A **pie** chart shows composition; keep it to a handful of slices."],
   ["scatter", "A **scatter** chart shows the relationship between two numeric measures."],
   ["dualAxes", "A **mixed** chart plots two measures with different scales."],
   ["funnel", "A **funnel** chart ranks stages or segments by size."],
   ["heatmap", "A **heatmap** shows intensity across two categories."],
   ["histogram", "A **histogram** shows the distribution of one numeric field."],
   ["radar", "A **radar** chart compares profiles across several dimensions."],
   ["map", "A **map** chart colors geographic regions from a joined column; here, customers by state."]
];

/**
 * Screen: every chart type in the gallery notebook.
 *
 * Each chart block carries its own configuration and inline data, so the
 * screenshot shows exactly what a reader gets when the notebook is reopened.
 */
export default {
   translations: {
      "zh-CN": {
         steps: {
            "open-gallery": {
               caption: "从项目文件中打开图表示例笔记本。"
            },
            "line-chart": {
               caption: "**折线图**展示某个指标随时间的变化，适用于呈现趋势。"
            },
            "bar-chart": {
               caption: "**条形图**使用水平条比较类别，在标签较长时仍易于阅读。"
            },
            "column-chart": {
               caption: "**柱形图**以垂直方向比较类别。"
            },
            "area-chart": {
               caption: "**面积图**强调总量或累计值。"
            },
            "pie-chart": {
               caption: "**饼图**展示构成比例；切片数量宜少。"
            },
            "scatter-chart": {
               caption: "**散点图**展示两个数值指标之间的关系。"
            },
            "dualAxes-chart": {
               caption: "**混合图**使用不同刻度绘制两个指标。"
            },
            "funnel-chart": {
               caption: "**漏斗图**按大小对阶段或细分进行排序。"
            },
            "heatmap-chart": {
               caption: "**热力图**展示两个类别之间的强度分布。"
            },
            "histogram-chart": {
               caption: "**直方图**展示单个数值字段的分布。"
            },
            "radar-chart": {
               caption: "**雷达图**在多个维度上比较画像。"
            },
            "map-chart": {
               caption: "**地图**图表按关联的数值列为地理区域着色，例如各州的客户数量。"
            },
         }
      }
   },
   id: "screen:chart-gallery",
   page: "06-chart-results",
   stage: "configured",
   collapseSidebar: true,
   order: 70,
   goto: "/project/local/files",
   steps: [
      {
         id: "open-gallery",
         caption: "Open the chart gallery notebook from the project files.",
         before: async (page) => {
            await page.getByText("chart-gallery.kontext").first().click();
            await page.waitForURL((url) => url.pathname.includes("/notebook/"));
            await page.getByRole("heading", { name: "Chart gallery" }).waitFor();
            // Charts render asynchronously; wait for the first canvas before the
            // first screenshot so the image does not depend on load timing.
            const firstChart = page.locator(
               `[data-id="${blockIds.gallery.line}"]`
            );
            await firstChart.scrollIntoViewIfNeeded();
            await firstChart.locator("canvas, svg").first().waitFor({ state: "visible" });
            await page.waitForTimeout(800);
            await page.evaluate(() => window.scrollTo(0, 0));
         }
      },
      ...charts.map(([key, caption]) => ({
         id: `${key}-chart`,
         caption,
         target: (page) => page.locator(`[data-id="${blockIds.gallery[key]}"]`)
      }))
   ]
};
