/// <reference types="jest" />

import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import ToolResultView from "../ToolResultView";

jest.mock("@ant-design/x", () => {
   const React = jest.requireActual<typeof import("react")>("react");

   return {
      CodeHighlighter: ({ children }: { children: React.ReactNode }) =>
         React.createElement("pre", null, children)
   };
});

jest.mock("@kontext-tech/icons", () => {
   const React = jest.requireActual<typeof import("react")>("react");

   const StubIcon = ({ "data-testid": testId }: { "data-testid"?: string }) =>
      React.createElement("span", { "data-testid": testId ?? "icon" });

   return {
      FileChartLineOutlined: () =>
         React.createElement(StubIcon, { "data-testid": "chart-icon" }),
      FileImageOutlined: () =>
         React.createElement(StubIcon, { "data-testid": "image-icon" }),
      FileTextOutlined: () =>
         React.createElement(StubIcon, { "data-testid": "file-icon" }),
      NotebookOutlined: () =>
         React.createElement(StubIcon, { "data-testid": "notebook-icon" }),
      TableOutlined: () =>
         React.createElement(StubIcon, { "data-testid": "table-icon" }),
      RightOutlined: () =>
         React.createElement(StubIcon, { "data-testid": "right-icon" })
   };
});

describe("ToolResultView", () => {
   it("renders Python outputs, saved-table artifact chips, and raw JSON on demand", () => {
      const onOpenArtifact = jest.fn();
      const result = {
         type: "python_execution",
         success: true,
         message: "Ran code",
         outputs: [
            {
               type: "text",
               mimeType: "text/plain",
               content: "hello stdout"
            },
            {
               type: "image",
               mimeType: "image/png",
               content: "AAAA"
            }
         ],
         savedTables: [
            {
               dataTableId: "dt-1",
               title: "Summary Table",
               rowCount: 5
            }
         ]
      };

      render(
         <ToolResultView
            result={JSON.stringify(result)}
            onOpenArtifact={onOpenArtifact}
         />
      );

      expect(screen.getByText("hello stdout")).toBeInTheDocument();
      expect(screen.getByAltText("Python output image")).toHaveAttribute(
         "src",
         "data:image/png;base64,AAAA"
      );

      fireEvent.click(screen.getByRole("button", { name: /Summary Table/ }));
      expect(onOpenArtifact).toHaveBeenCalledWith("dt-1");

      expect(screen.queryByText(/"type": "python_execution"/)).toBeNull();
      fireEvent.click(screen.getByRole("button", { name: /raw json/i }));
      expect(
         screen.getByText(/"type": "python_execution"/)
      ).toBeInTheDocument();
   });

   it("lists catalog search results instead of dumping JSON", () => {
      const result = {
         type: "catalog_search",
         success: true,
         message: "Found tables",
         tables: [
            { schemaName: "main", tableName: "orders" },
            { schemaName: "main", tableName: "customers" }
         ]
      };

      render(<ToolResultView result={result} />);

      expect(screen.getByText("main.orders")).toBeInTheDocument();
      expect(screen.getByText("main.customers")).toBeInTheDocument();
   });

   it("renders object preview rows using their keys when columns are omitted", () => {
      const result = {
         type: "sql_execution",
         success: true,
         message: "Query completed",
         preview: {
            title: "Result",
            table: {
               rows: [{ region: "US", revenue: 523 }]
            }
         }
      };

      render(<ToolResultView result={result} />);

      expect(screen.getByText("region")).toBeInTheDocument();
      expect(screen.getByText("revenue")).toBeInTheDocument();
      expect(screen.getByText("US")).toBeInTheDocument();
      expect(screen.getByText("523")).toBeInTheDocument();
   });

   it("shows failures as an alert with the raw payload behind a toggle", () => {
      render(
         <ToolResultView
            result={{
               type: "python_execution",
               success: false,
               message: "Execution failed",
               error: "boom"
            }}
         />
      );

      expect(screen.getByText("boom")).toBeInTheDocument();
      expect(
         screen.getByRole("button", { name: /raw json/i })
      ).toBeInTheDocument();
   });

   it("hides artifact chips for working tables outside session artifacts", () => {
      render(
         <ToolResultView
            result={{
               type: "sql_execution",
               success: true,
               message: "Query executed",
               dataRef: { dataId: "working-1" },
               preview: { title: "Working Table" }
            }}
            artifacts={[]}
            onOpenArtifact={jest.fn()}
         />
      );

      expect(screen.queryByText("Working Table")).toBeNull();
   });
});
