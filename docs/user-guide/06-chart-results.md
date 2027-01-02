# Chart results

Charts are notebook blocks or standalone `.chart` files. Both keep their
configuration and data together, so a chart reopens exactly as you left it.

## Chart types

| Chart | Use it for |
| --- | --- |
| Line | Trends over time |
| Bar | Comparing categories with long labels |
| Column | Comparing categories vertically |
| Area | Volume or a running total |
| Pie | Composition across a few slices |
| Scatter | The relationship between two numeric measures |
| Mixed (dual axes) | Two measures with different scales |
| Funnel | Stages or segments ranked by size |
| Heatmap | Intensity across two categories |
| Histogram | The distribution of one numeric field |
| Box | Median, quartiles, and outliers per category |
| Radar | Profiles across several dimensions |
| Map | Coloring geographic regions by a joined value |

## Adjust a chart

Select **Edit** on a `.chart` file, or **Configure Chart** on a notebook chart
block. The editor sets the chart type, color palette, number format, and field
mapping: category and value, aggregation, series grouping, stacking, and
grouping of side-by-side series. The preview updates as you change a setting;
**Save to File** saves a `.chart` file and **Save Chart** saves a notebook
chart block.

Charts read embedded data or a saved data table, and a chart built from a
notebook query points at that result table.

<!-- docs:capture 06-chart-results#2 hash=607bf0d73b04 -->
1. Open a **.chart** file and select **Edit** to change its type, fields, palette, and number format.
   ![Open a .chart file and select Edit to change its type, fields, palette, and number format.](assets/06-chart-results/edit-chart.png)
<!-- /docs:capture -->

<!-- docs:capture 06-chart-results#3 hash=fdd1b38b18fe -->
1. Select **Edit** on a chart and change its type. The preview updates before you save the file.
   ![Select Edit on a chart and change its type. The preview updates before you save the file.](assets/06-chart-results/chart-types.gif)
<!-- /docs:capture -->

## Map charts

A **map** chart colors regions on a map by a numeric column in your data. It
ships Australian boundaries only — Statistical Areas (SA3, SA4), States and
Territories (STE), and Local Government Areas (LGA), from the ABS ASGS Edition
3 dataset.

1. The data table needs one row per region: a column whose values match the
   region codes (`kv_id`, for example ABS SA3 codes) and a numeric column to
   color by.
2. In the chart editor, choose the **map** type, the admin level, the region
   id column, and the value column.
3. STE, SA3 and LGA boundaries are built into the app and work offline. SA4
   boundaries stream on demand from our map-data release.

For example, the gallery's map colors each state and territory by how many
customers have their primary address there, counting from the synthetic
banking dataset's `customer`, `party_address`, and `address` tables.

## Export a chart

Select the download icon in the chart's top-right corner to open the export
menu:

- **Export as Image → PNG Image** saves the rendered chart. The file is named
  after the chart title and uses a white background.
- **Export Data → CSV File** saves the rows behind the chart for a spreadsheet.
- **Export Data → JSON File** saves the same rows as structured JSON.

The data options are disabled when the chart has no rows to export.

## Chart gallery

The gallery below shows the main chart types using the synthetic banking dataset. Each
block keeps its own data table, so the charts are readable without running the
notebook.

<!-- docs:capture 06-chart-results hash=948657d01aea -->
1. Open the chart gallery notebook from the project files.
   ![Open the chart gallery notebook from the project files.](assets/06-chart-results/open-gallery.png)
2. A **line** chart shows a measure over time; use it for trends.
   ![A line chart shows a measure over time; use it for trends.](assets/06-chart-results/line-chart.png)
3. A **bar** chart compares categories with horizontal bars, which stay readable with long labels.
   ![A bar chart compares categories with horizontal bars, which stay readable with long labels.](assets/06-chart-results/bar-chart.png)
4. A **column** chart compares categories vertically.
   ![A column chart compares categories vertically.](assets/06-chart-results/column-chart.png)
5. An **area** chart emphasizes volume or a running total.
   ![An area chart emphasizes volume or a running total.](assets/06-chart-results/area-chart.png)
6. A **pie** chart shows composition; keep it to a handful of slices.
   ![A pie chart shows composition; keep it to a handful of slices.](assets/06-chart-results/pie-chart.png)
7. A **scatter** chart shows the relationship between two numeric measures.
   ![A scatter chart shows the relationship between two numeric measures.](assets/06-chart-results/scatter-chart.png)
8. A **mixed** chart plots two measures with different scales.
   ![A mixed chart plots two measures with different scales.](assets/06-chart-results/dualAxes-chart.png)
9. A **funnel** chart ranks stages or segments by size.
   ![A funnel chart ranks stages or segments by size.](assets/06-chart-results/funnel-chart.png)
10. A **heatmap** shows intensity across two categories.
   ![A heatmap shows intensity across two categories.](assets/06-chart-results/heatmap-chart.png)
11. A **histogram** shows the distribution of one numeric field.
   ![A histogram shows the distribution of one numeric field.](assets/06-chart-results/histogram-chart.png)
12. A **radar** chart compares profiles across several dimensions.
   ![A radar chart compares profiles across several dimensions.](assets/06-chart-results/radar-chart.png)
13. A **map** chart colors geographic regions from a joined column; here, customers by state.
   ![A map chart colors geographic regions from a joined column; here, customers by state.](assets/06-chart-results/map-chart.png)
<!-- /docs:capture -->
