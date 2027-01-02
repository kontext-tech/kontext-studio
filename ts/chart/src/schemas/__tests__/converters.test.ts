import { convertChartConfig } from "../converters";
// Mock types since we might not have access to full schema types in test environment easily
// or just use any to bypass strict checks for this unit test

describe("convertChartConfig", () => {
   it("adds scale formatter to line chart", () => {
      const config: Record<string, unknown> = {
         chartType: "line",
         title: "Test Chart",
         xField: "date",
         yField: "value",
         data: [{ date: "2023-01-01", value: 1000 }]
      };
      const converted = convertChartConfig(config) as Record<string, unknown>;
      expect(converted.scale).toBeDefined();
      expect(converted.scale.y).toBeDefined();
      expect(converted.scale.y.formatter).toBeDefined();
      expect(converted.scale.y.formatter(1000)).toBe("1,000");
      expect(converted.axis.y.labelFormatter(1000)).toBe("1,000");
   });

   it("adds scale formatter to bar chart", () => {
      const config: Record<string, unknown> = {
         chartType: "bar",
         title: "Test Chart",
         xField: "category",
         yField: "sales",
         data: [{ category: "A", sales: 2500000 }]
      };
      const converted = convertChartConfig(config) as Record<string, unknown>;
      expect(converted.scale).toBeDefined();
      expect(converted.scale.y).toBeDefined();
      expect(converted.scale.y.formatter(2500000)).toBe("2.5M");
      expect(converted.axis.y.labelFormatter(2500000)).toBe("2.5M");
   });

   it("adds axis formatters to scatter chart", () => {
      const config: Record<string, unknown> = {
         chartType: "scatter",
         title: "Scatter",
         xField: "price",
         yField: "volume",
         numberFormat: "short",
         data: [
            { price: 1500, volume: 2500000 },
            { price: 2500, volume: 3000000 }
         ]
      };
      const converted = convertChartConfig(config) as Record<string, unknown>;
      expect(converted.axis.x.labelFormatter(2000)).toBe("2,000");
      expect(converted.axis.y.labelFormatter(2500000)).toBe("2.5M");
      expect(converted.scale.x.formatter(2000)).toBe("2,000");
      expect(converted.scale.y.formatter(2500000)).toBe("2.5M");
      expect(converted.tooltip.items[0].valueFormatter(1234.56)).toBe(
         "1,234.56"
      );
   });

   it("leaves non-numeric scatter x values unformatted", () => {
      const config: Record<string, unknown> = {
         chartType: "scatter",
         title: "Scatter",
         xField: "code",
         yField: "sales",
         numberFormat: "short",
         data: [
            { code: "07001", sales: 1500 },
            { code: "07002", sales: 2500 }
         ]
      };
      const converted = convertChartConfig(config) as Record<string, unknown>;
      expect(converted.axis.x).toBeUndefined();
      expect(converted.scale.x).toBeUndefined();
      expect(converted.tooltip.items[0].valueFormatter).toBeUndefined();
      expect(converted.tooltip.items[1].valueFormatter(1500)).toBe("1,500");
   });

   it("adds axis formatters to dual axes chart", () => {
      const config: Record<string, unknown> = {
         chartType: "dualAxes",
         xField: "month",
         leftYField: "txn_count",
         rightYField: "total_amount",
         numberFormat: "thousands",
         data: [{ month: "Jan", txn_count: 1000, total_amount: 1000000 }]
      };
      const converted = convertChartConfig(config) as Record<string, unknown>;
      expect(converted.scale).toBeUndefined();
      expect(converted.children[0].scale.y.formatter(1000)).toBe("1K");
      expect(converted.children[1].scale.y.formatter(1000000)).toBe("1,000K");

      expect(converted.children[0].axis.y.labelFormatter(1000)).toBe("1K");
      expect(converted.children[1].axis.y.labelFormatter(1000000)).toBe(
         "1,000K"
      );
   });

   it("passes histogram bin field through converter", () => {
      const config: Record<string, unknown> = {
         chartType: "histogram",
         title: "Histogram",
         height: 400,
         binField: "value",
         data: [{ value: 10 }]
      };
      const converted = convertChartConfig(config) as Record<string, unknown>;
      expect(converted.binField).toBe("value");
   });

   it("passes box type through converter", () => {
      const config: Record<string, unknown> = {
         chartType: "box",
         title: "Box",
         height: 400,
         xField: "category",
         yField: "value",
         boxType: "boxplot",
         data: [{ category: "A", value: [1, 2, 3, 4, 5] }]
      };
      const converted = convertChartConfig(config) as Record<string, unknown>;
      expect(converted.boxType).toBe("boxplot");
   });

   it("adds scale formatter to radar chart", () => {
      const config: Record<string, unknown> = {
         chartType: "radar",
         title: "Radar",
         height: 400,
         xField: "metric",
         yField: "score",
         coordinateType: "radar",
         data: [{ metric: "A", score: 2500000 }],
         scale: {
            score: {
               domain: [0, 100]
            }
         }
      };
      const converted = convertChartConfig(config) as Record<string, unknown>;
      expect(converted.coordinateType).toBe("polar");
      expect(converted.scale).toBeDefined();
      expect(converted.scale.y).toBeDefined();
      expect(converted.scale.y.formatter(2500000)).toBe("2.5M");
      expect(converted.scale.y.domain).toEqual([0, 100]);
      expect(converted.tooltip.items[0].valueFormatter(2500000.5)).toBe(
         "2,500,000.5"
      );
      expect(converted.axis.y.labelFormatter(2500000)).toBe("2.5M");
   });

   it("preserves disabled radar axis and custom formatters", () => {
      const disabled = convertChartConfig({
         chartType: "radar",
         title: "Radar",
         height: 400,
         xField: "metric",
         yField: "score",
         axis: { y: false },
         data: [{ metric: "A", score: 10 }]
      }) as Record<string, unknown>;
      expect(disabled.axis.y).toBe(false);

      const customAxisFormatter = (value: number) => `${value}!`;
      const customScaleFormatter = (value: number) => `${value}?`;
      const custom = convertChartConfig({
         chartType: "radar",
         title: "Radar",
         height: 400,
         xField: "metric",
         yField: "score",
         axis: { y: { labelFormatter: customAxisFormatter } },
         scale: { score: { formatter: customScaleFormatter } },
         data: [{ metric: "A", score: 10 }]
      }) as Record<string, unknown>;
      expect(custom.axis.y.labelFormatter).toBe(customAxisFormatter);
      expect(custom.scale.y.formatter).toBe(customScaleFormatter);
   });

   it("formats tooltips with full precision", () => {
      const config: Record<string, unknown> = {
         chartType: "line",
         title: "Revenue",
         xField: "month",
         yField: "revenue",
         data: [
            { month: "Jan", revenue: 1234567.891 },
            { month: "Feb", revenue: 523.06 }
         ]
      };
      const converted = convertChartConfig(config) as Record<string, unknown>;
      expect(converted.tooltip.items[0].valueFormatter(523.06)).toBe("523.06");
      expect(converted.scale.y.formatter(1500000)).toBe("1.5M");
      expect(converted.axis.y.labelFormatter(1500000)).toBe("1.5M");
   });

   it("formats funnel labels and tooltips", () => {
      const config: Record<string, unknown> = {
         chartType: "funnel",
         title: "Funnel",
         height: 320,
         xField: "country",
         yField: "revenue",
         data: [
            { country: "USA", revenue: 523.06 },
            { country: "Canada", revenue: 195.1 }
         ]
      };
      const converted = convertChartConfig(config) as Record<string, unknown>;
      expect(converted.label.formatter(523.06)).toBe("523.06");
      const tooltipItem = converted.tooltip.items[0]({
         country: "USA",
         revenue: 523.06
      });
      expect(tooltipItem).toEqual({ name: "USA", value: "523.06" });

      const forced = convertChartConfig({
         ...config,
         numberFormat: "thousands"
      }) as Record<string, unknown>;
      expect(forced.label.formatter(1234.56)).toBe("1.23K");

      const customFormatter = () => "custom";
      const custom = convertChartConfig({
         ...config,
         label: { formatter: customFormatter }
      }) as Record<string, unknown>;
      expect(custom.label.formatter).toBe(customFormatter);
   });

   it("adds scale formatter to histogram and box charts", () => {
      const histogram = convertChartConfig({
         chartType: "histogram",
         title: "Histogram",
         height: 400,
         binField: "total",
         numberFormat: "short",
         data: [{ total: 1500 }]
      }) as Record<string, unknown>;
      expect(histogram.scale.x.formatter(1500)).toBe("1,500");
      expect(histogram.axis.x.labelFormatter(1500)).toBe("1,500");
      expect(histogram.axis.y.labelFormatter(1500)).toBe("1,500");

      const box = convertChartConfig({
         chartType: "box",
         title: "Box",
         height: 400,
         xField: "category",
         yField: "value",
         boxType: "box",
         numberFormat: "short",
         data: [{ category: "A", value: 2500000 }],
         scale: {
            value: { domain: [0, 3000000] }
         }
      }) as Record<string, unknown>;
      expect(box.scale.y.formatter(2500000)).toBe("2.5M");
      expect(box.scale.y.domain).toEqual([0, 3000000]);
      expect(box.tooltip.items[0].valueFormatter(2500000.5)).toBe(
         "2,500,000.5"
      );
      expect(box.axis.y.labelFormatter(2500000)).toBe("2.5M");
   });

   it("formats heatmap tooltip values", () => {
      const config: Record<string, unknown> = {
         chartType: "heatmap",
         title: "Heatmap",
         height: 320,
         xField: "genre",
         yField: "country",
         colorField: "revenue",
         data: [{ genre: "Rock", country: "USA", revenue: 523.06 }]
      };
      const converted = convertChartConfig(config) as Record<string, unknown>;
      expect(converted.tooltip.title.valueFormatter(523.06)).toBe("523.06");
   });

   describe("stacked series ordering", () => {
      const scatteredData = [
         { age_band: "18-24", country: "CN", count: 16 },
         { age_band: "18-24", country: "USA", count: 13 },
         { age_band: "18-24", country: "AUS", count: 12 },
         { age_band: "25-34", country: "AUS", count: 50 },
         { age_band: "25-34", country: "CN", count: 47 },
         { age_band: "25-34", country: "USA", count: 50 }
      ];

      type StackOrderBy = (datum: Record<string, unknown>) => number;

      const expectConsistentStackOrder = (
         converted: Record<string, unknown>
      ) => {
         const stack = converted.stack as { orderBy: StackOrderBy };
         expect(typeof stack.orderBy).toBe("function");
         const secondBand = scatteredData.filter(
            (row) => row.age_band === "25-34"
         );
         const ordered = [...secondBand]
            .sort((a, b) => stack.orderBy(a) - stack.orderBy(b))
            .map((row) => row.country);
         expect(ordered).toEqual(["CN", "USA", "AUS"]);
      };

      it.each(["bar", "column", "area"])(
         "orders %s stacks by global series order",
         (chartType) => {
            const converted = convertChartConfig({
               chartType,
               title: "Customer Count",
               height: 400,
               xField: "age_band",
               yField: "count",
               colorField: "country",
               stack: true,
               data: scatteredData
            }) as Record<string, unknown>;
            expectConsistentStackOrder(converted);
         }
      );

      it("orders histogram stacks by series order", () => {
         const converted = convertChartConfig({
            chartType: "histogram",
            title: "Histogram",
            height: 400,
            binField: "count",
            colorField: "country",
            stack: true,
            data: scatteredData
         }) as Record<string, unknown>;
         expectConsistentStackOrder(converted);
      });

      it("orders stacked dual axes children by their series order", () => {
         const converted = convertChartConfig({
            chartType: "dualAxes",
            title: "Mixed",
            height: 400,
            xField: "age_band",
            leftYField: "count",
            leftChartType: "interval",
            leftColorField: "country",
            leftStack: true,
            rightYField: "total",
            rightChartType: "area",
            rightColorField: "country",
            rightStack: true,
            data: scatteredData.map((row) => ({ ...row, total: row.count }))
         }) as Record<string, unknown>;
         const children = converted.children as Record<string, unknown>[];
         expectConsistentStackOrder(children[0]);
         expectConsistentStackOrder(children[1]);
      });

      it("preserves explicit stack options and user orderBy", () => {
         const converted = convertChartConfig({
            chartType: "bar",
            title: "Count",
            height: 400,
            xField: "age_band",
            yField: "count",
            colorField: "country",
            stack: { reverse: true },
            data: scatteredData
         }) as Record<string, unknown>;
         const stack = converted.stack as Record<string, unknown>;
         expect(stack.reverse).toBe(true);
         expect(typeof stack.orderBy).toBe("function");

         const customOrderBy = ["count"];
         const preserved = convertChartConfig({
            chartType: "bar",
            title: "Count",
            height: 400,
            xField: "age_band",
            yField: "count",
            colorField: "country",
            stack: { orderBy: customOrderBy },
            data: scatteredData
         }) as Record<string, unknown>;
         expect((preserved.stack as Record<string, unknown>).orderBy).toBe(
            customOrderBy
         );
      });

      it("leaves single-series and unstacked charts unchanged", () => {
         const singleSeries = convertChartConfig({
            chartType: "bar",
            title: "Count",
            height: 400,
            xField: "age_band",
            yField: "count",
            colorField: "country",
            stack: true,
            data: [
               { age_band: "18-24", country: "CN", count: 16 },
               { age_band: "25-34", country: "CN", count: 47 }
            ]
         }) as Record<string, unknown>;
         expect(singleSeries.stack).toBe(true);

         const unstacked = convertChartConfig({
            chartType: "bar",
            title: "Count",
            height: 400,
            xField: "age_band",
            yField: "count",
            colorField: "country",
            data: scatteredData
         }) as Record<string, unknown>;
         expect(unstacked.stack).toBeUndefined();
      });
   });
});
