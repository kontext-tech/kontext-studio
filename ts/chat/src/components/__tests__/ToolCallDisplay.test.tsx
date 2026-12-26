/// <reference types="jest" />

import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import type { ChatToolCallSegment } from "../../types/chat";
import ToolCallDisplay from "../ToolCallDisplay";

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
      CheckOutlined: () =>
         React.createElement(StubIcon, { "data-testid": "check-icon" }),
      CloseOutlined: () =>
         React.createElement(StubIcon, { "data-testid": "close-icon" }),
      LoadingOutlined: () =>
         React.createElement(StubIcon, { "data-testid": "loading-icon" }),
      RightOutlined: () =>
         React.createElement(StubIcon, { "data-testid": "right-icon" })
   };
});

jest.mock("../../hooks/useInstallMissingPythonPackage", () => ({
   useInstallMissingPythonPackage: () => ({
      install: () => Promise.resolve(),
      installingModule: null
   })
}));

jest.mock("../MarkdownRenderer", () => {
   const React = jest.requireActual<typeof import("react")>("react");

   return {
      __esModule: true,
      default: ({ content }: { content: string }) =>
         React.createElement(
            "div",
            { "data-testid": "markdown-renderer" },
            content
         )
   };
});

const makeToolCall = (
   overrides: Partial<ChatToolCallSegment> = {}
): ChatToolCallSegment =>
   ({
      segmentType: "tool_call",
      cid: "segment-1",
      parentId: null,
      toolCallId: "tool-call-1",
      toolName: "execute_python_code",
      toolArgs: {},
      toolCallError: null,
      result: null,
      status: "completed",
      error: null,
      ...overrides
   }) as ChatToolCallSegment;

describe("ToolCallDisplay", () => {
   it("renders tool arguments with ellipsis-friendly rows", () => {
      const toolCall = makeToolCall({
         toolArgs: {
            notebook_id: "nb-123",
            runtime: {
               profile: "managed"
            },
            packages: ["numpy", "pandas"],
            code: "print('hello')",
            empty_value: ""
         }
      });

      render(<ToolCallDisplay toolCall={toolCall} allSegments={[toolCall]} />);

      fireEvent.click(screen.getByRole("button"));

      expect(screen.getByText("Arguments")).toBeInTheDocument();
      expect(screen.getByText("notebook_id")).toHaveAttribute(
         "title",
         "notebook_id"
      );
      expect(screen.getByText("nb-123")).toHaveAttribute("title", "nb-123");
      expect(screen.getByText("runtime.profile")).toBeInTheDocument();
      expect(screen.getByText("managed")).toBeInTheDocument();
      expect(screen.getByText("packages[0]")).toBeInTheDocument();
      expect(screen.getByText("numpy")).toBeInTheDocument();
      expect(screen.getByText("packages[1]")).toBeInTheDocument();
      expect(screen.getByText("pandas")).toBeInTheDocument();
      expect(screen.getByText("empty_value")).toBeInTheDocument();
      expect(screen.getByText('""')).toBeInTheDocument();
      expect(screen.getByText("code")).toBeInTheDocument();
      expect(screen.getByText("print('hello')")).toHaveStyle({
         overflow: "hidden",
         textOverflow: "ellipsis",
         whiteSpace: "nowrap"
      });
   });

   it("shows a plain-language summary and keeps the raw result collapsed", () => {
      const toolCall = makeToolCall({
         toolName: "execute_sql",
         result: JSON.stringify({
            type: "sql_execution",
            success: true,
            message: "Query completed",
            dataRef: {
               tableName: "orders",
               code: "select region from orders"
            },
            preview: {
               title: "Result",
               table: { rowCount: 3, rows: [] }
            }
         })
      });

      render(<ToolCallDisplay toolCall={toolCall} allSegments={[toolCall]} />);

      expect(screen.getByText("Queried orders · 3 rows")).toBeInTheDocument();
      expect(screen.queryByText(/Query completed/)).toBeNull();

      fireEvent.click(screen.getByRole("button"));

      expect(screen.getByText(/Query completed/)).toBeInTheDocument();
   });

   it("offers to install a missing optional Python package", () => {
      const toolCall = makeToolCall({
         status: "error",
         result: JSON.stringify({
            type: "python_execution",
            success: false,
            error: "ModuleNotFoundError: No module named 'statsmodels'"
         })
      });

      render(<ToolCallDisplay toolCall={toolCall} allSegments={[toolCall]} />);

      expect(
         screen.getByText("This run needs the optional package “statsmodels”.")
      ).toBeInTheDocument();
      expect(
         screen.getByRole("button", { name: "Install statsmodels" })
      ).toBeInTheDocument();
   });

   it("does not offer an install for ordinary failures", () => {
      const toolCall = makeToolCall({
         status: "error",
         result: JSON.stringify({
            type: "python_execution",
            success: false,
            error: "ZeroDivisionError: division by zero"
         })
      });

      render(<ToolCallDisplay toolCall={toolCall} allSegments={[toolCall]} />);

      expect(screen.queryByText(/optional package/)).toBeNull();
   });

   it("auto-expands delegation calls and shows flattened delegation arguments", () => {
      const toolCall = makeToolCall({
         toolName: "delegate_task_to_member",
         status: "started",
         toolArgs: {
            member_id: "notebook_agent",
            transfer: {
               notebook_id: "nb-456",
               block_id: "block-789"
            }
         }
      });

      render(<ToolCallDisplay toolCall={toolCall} allSegments={[toolCall]} />);

      expect(
         screen.getByText("Run Sub Agent: notebook_agent")
      ).toBeInTheDocument();
      expect(screen.getByText("member_id")).toBeInTheDocument();
      expect(screen.getByText("notebook_agent")).toBeInTheDocument();
      expect(screen.getByText("transfer.notebook_id")).toBeInTheDocument();
      expect(screen.getByText("nb-456")).toBeInTheDocument();
      expect(screen.getByText("transfer.block_id")).toBeInTheDocument();
      expect(screen.getByText("block-789")).toBeInTheDocument();
   });

   it("shows the sub-agent name and token usage on a delegation call", () => {
      const toolCall = makeToolCall({
         toolName: "delegate_task_to_member",
         toolArgs: { member_id: "project-1-sql" },
         agentName: "SQL Agent",
         usage: {
            inputTokens: 68_478,
            outputTokens: 6_916,
            totalTokens: 75_394
         }
      });

      render(<ToolCallDisplay toolCall={toolCall} allSegments={[toolCall]} />);

      expect(screen.getByText("Run Sub Agent: SQL Agent")).toBeInTheDocument();
      const usage = screen.getByTestId("tool-call-usage");
      expect(usage).toHaveTextContent("68.5K in · 6.9K out");
      expect(usage).toHaveAttribute("title", "68,478 in · 6,916 out");
   });
});
