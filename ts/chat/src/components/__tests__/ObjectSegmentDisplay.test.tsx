/// <reference types="jest" />

import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import type { ChatObjectSegment } from "../../types/chat";
import ObjectSegmentDisplay from "../ObjectSegmentDisplay";

jest.mock("@ant-design/x", () => {
   const React = jest.requireActual<typeof import("react")>("react");

   return {
      CodeHighlighter: ({ children }: { children: React.ReactNode }) =>
         React.createElement("pre", null, children)
   };
});

jest.mock("@kontext-tech/icons", () => {
   const React = jest.requireActual<typeof import("react")>("react");

   const StubIcon = () => React.createElement("span", null, "icon");

   return {
      BarChartOutlined: StubIcon,
      CodeOutlined: StubIcon,
      DatabaseOutlined: StubIcon,
      FileTextOutlined: StubIcon,
      TableOutlined: StubIcon
   };
});

const makeSegment = (data: Record<string, unknown>): ChatObjectSegment =>
   ({
      segmentType: "object",
      cid: "segment-1",
      parentId: null,
      data
   }) as ChatObjectSegment;

describe("ObjectSegmentDisplay", () => {
   it("renders a data table with its row count and opens the artifact", () => {
      const onOpenArtifact = jest.fn();

      render(
         <ObjectSegmentDisplay
            segment={makeSegment({
               kind: "table",
               title: "orders",
               rowCount: 12,
               dataId: "table-1"
            })}
            onOpenArtifact={onOpenArtifact}
         />
      );

      expect(screen.getByText("orders")).toBeInTheDocument();
      expect(screen.getByText("12 rows")).toBeInTheDocument();

      fireEvent.click(screen.getByRole("button", { name: "Open data" }));

      expect(onOpenArtifact).toHaveBeenCalledWith("table-1");
   });

   it("infers a chart from chart fields and opens it", () => {
      const onOpenArtifact = jest.fn();

      render(
         <ObjectSegmentDisplay
            segment={makeSegment({
               name: "Revenue by month",
               chartType: "bar",
               chartId: "chart-1"
            })}
            onOpenArtifact={onOpenArtifact}
         />
      );

      expect(screen.getByText("Revenue by month")).toBeInTheDocument();

      fireEvent.click(screen.getByRole("button", { name: "Open chart" }));

      expect(onOpenArtifact).toHaveBeenCalledWith("chart-1");
   });

   it("reveals the SQL behind a query payload", () => {
      render(
         <ObjectSegmentDisplay
            segment={makeSegment({
               kind: "sql",
               title: "Query result",
               sql: "select count(*) from orders",
               language: "sql",
               dataId: "table-2"
            })}
         />
      );

      expect(screen.queryByText("select count(*) from orders")).toBeNull();

      fireEvent.click(screen.getByRole("button", { name: "View query" }));

      expect(
         screen.getByText("select count(*) from orders")
      ).toBeInTheDocument();
   });

   it("renders image payloads inline", () => {
      render(
         <ObjectSegmentDisplay
            segment={makeSegment({
               kind: "image",
               imageUrl: "https://example.com/chart.png",
               caption: "Monthly revenue"
            })}
         />
      );

      const image = screen.getByRole("img", { name: "Monthly revenue" });

      expect(image).toHaveAttribute("src", "https://example.com/chart.png");
   });

   it("falls back to raw JSON for unknown payloads", () => {
      render(<ObjectSegmentDisplay segment={makeSegment({ foo: "bar" })} />);

      expect(screen.getByText(/"foo": "bar"/)).toBeInTheDocument();
   });
});
