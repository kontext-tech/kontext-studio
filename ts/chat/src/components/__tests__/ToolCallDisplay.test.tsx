/// <reference types="jest" />

import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import type { Artifact } from "@kontext-tech/schema";
import type { ChatMessageSegment, ChatToolCallSegment } from "../../types/chat";
import type { PendingPythonApproval } from "../../types/chat";
import ToolCallDisplay from "../ToolCallDisplay";

jest.mock("@ant-design/x", () => {
   const React = jest.requireActual<typeof import("react")>("react");

   return {
      CodeHighlighter: ({
         children,
         lang
      }: {
         children: React.ReactNode;
         lang?: string;
      }) => React.createElement("pre", { "data-lang": lang }, children)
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
         React.createElement(StubIcon, { "data-testid": "right-icon" }),
      FileChartLineOutlined: () =>
         React.createElement(StubIcon, { "data-testid": "chart-icon" }),
      FileImageOutlined: () =>
         React.createElement(StubIcon, { "data-testid": "image-icon" }),
      FileTextOutlined: () =>
         React.createElement(StubIcon, { "data-testid": "file-icon" }),
      NotebookOutlined: () =>
         React.createElement(StubIcon, { "data-testid": "notebook-icon" }),
      TableOutlined: () =>
         React.createElement(StubIcon, { "data-testid": "table-icon" })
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
   it("renders code arguments as a block and hides internal ids", () => {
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

      fireEvent.click(
         screen.getByRole("button", { name: /execute python code/i })
      );

      expect(screen.getByText("Arguments")).toBeInTheDocument();
      expect(screen.getByText("print('hello')")).toBeInTheDocument();
      expect(screen.getByText("numpy, pandas")).toBeInTheDocument();
      expect(screen.getByText('""')).toBeInTheDocument();
      expect(screen.queryByText("notebook_id")).toBeNull();
      expect(screen.queryByText("nb-123")).toBeNull();
      expect(screen.queryByText("runtime")).toBeNull();
      expect(screen.queryByText(/ids \(/i)).toBeNull();
   });

   it("shows a plain-language summary and renders a typed SQL result with raw JSON behind a toggle", () => {
      const toolCall = makeToolCall({
         toolName: "execute_sql",
         result: JSON.stringify({
            type: "sql_execution",
            success: true,
            message: "Query completed",
            dataRef: {
               dataId: "11111111-1111-1111-1111-111111111111",
               tableName: "orders",
               code: "select region from orders"
            },
            preview: {
               title: "Result",
               table: {
                  columns: [
                     { name: "Country", type: "string" },
                     { name: "Revenue", type: "number" }
                  ],
                  rowCount: 3,
                  rows: [
                     ["USA", 523],
                     ["Canada", 303]
                  ]
               }
            }
         })
      });

      render(<ToolCallDisplay toolCall={toolCall} allSegments={[toolCall]} />);

      expect(screen.getByText("Queried orders · 3 rows")).toBeInTheDocument();
      expect(screen.queryByText(/Query completed/)).toBeNull();
      expect(screen.queryByText("USA")).toBeNull();

      fireEvent.click(screen.getByRole("button", { name: /queried orders/i }));

      expect(screen.getByText("Result")).toBeInTheDocument();
      expect(screen.getByText("USA")).toBeInTheDocument();
      expect(screen.getByText("523")).toBeInTheDocument();
      expect(screen.getByText("orders")).toBeInTheDocument();
      expect(screen.queryByText(/Query completed/)).toBeNull();

      fireEvent.click(screen.getByRole("button", { name: /raw json/i }));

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

   it("auto-expands failed tool calls and shows the error", () => {
      const toolCall = makeToolCall({
         toolName: "execute_sql",
         status: "error",
         toolCallError: "relation does not exist"
      });

      render(<ToolCallDisplay toolCall={toolCall} allSegments={[toolCall]} />);

      expect(
         screen.getByText("Failed: relation does not exist")
      ).toBeInTheDocument();
      expect(screen.getByText("Error")).toBeInTheDocument();
      expect(screen.getByText("relation does not exist")).toBeInTheDocument();
   });

   it("auto-expands running delegation calls with live progress and hides the task prompt", () => {
      const toolCall = makeToolCall({
         toolName: "delegate_task_to_member",
         status: "started",
         toolArgs: {
            member_id: "notebook_agent",
            task: "Analyze the notebook totals",
            transfer: {
               notebook_id: "nb-456",
               block_id: "block-789"
            }
         }
      });

      render(<ToolCallDisplay toolCall={toolCall} allSegments={[toolCall]} />);

      expect(screen.getByText("Delegated to sub-agent")).toBeInTheDocument();
      expect(screen.getByText("Working...")).toBeInTheDocument();
      expect(screen.queryByText("Analyze the notebook totals")).toBeNull();
      expect(screen.queryByText("member_id")).toBeNull();
      expect(screen.queryByText("transfer")).toBeNull();
   });

   it("shows the task before the sub-agent trace once the delegation completes", () => {
      const running = makeToolCall({
         toolName: "delegate_task_to_member",
         status: "started",
         toolArgs: {
            member_id: "sql",
            task: "Find revenue by country"
         }
      });
      const nested = [
         {
            segmentType: "tool_call",
            cid: "nested-1",
            parentId: "tool-call-1",
            toolCallId: "child-1",
            toolName: "execute_sql",
            toolArgs: {},
            status: "started"
         }
      ] as ChatMessageSegment[];
      const renderNestedSegments = ({
         nestedSegments
      }: {
         nestedSegments: ChatMessageSegment[];
      }) => (
         <div data-testid="nested-trace">
            {`steps-${nestedSegments.length}`}
         </div>
      );

      const { rerender } = render(
         <ToolCallDisplay
            toolCall={running}
            allSegments={[running, ...nested]}
            renderNestedSegments={renderNestedSegments}
         />
      );

      expect(screen.getByTestId("nested-trace")).toHaveTextContent("steps-1");
      expect(screen.queryByText("Find revenue by country")).toBeNull();

      const completed = { ...running, status: "completed" as const };
      rerender(
         <ToolCallDisplay
            toolCall={completed}
            allSegments={[completed, ...nested]}
            renderNestedSegments={renderNestedSegments}
         />
      );

      fireEvent.click(
         screen.getByRole("button", { name: /delegated to sub-agent/i })
      );

      const task = screen.getByText("Find revenue by country");
      const trace = screen.getByTestId("nested-trace");
      expect(
         task.compareDocumentPosition(trace) & Node.DOCUMENT_POSITION_FOLLOWING
      ).toBeTruthy();
      expect(screen.queryByText("member_id")).toBeNull();
   });

   it("shows the sub-agent name and token usage when expanded", () => {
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

      expect(screen.getByText("Delegated to SQL Agent")).toBeInTheDocument();
      expect(screen.queryByTestId("tool-call-usage")).toBeNull();

      fireEvent.click(
         screen.getByRole("button", { name: /delegated to sql agent/i })
      );

      const usage = screen.getByTestId("tool-call-usage");
      expect(usage).toHaveTextContent("Tokens: 68.5K in · 6.9K out");
      expect(usage).toHaveAttribute("title", "68,478 in · 6,916 out");
   });

   it("renders search queries as text and SQL batch statements as a SQL block", () => {
      const searchCall = makeToolCall({
         toolName: "search_catalog",
         toolArgs: { query: "customer orders tables" }
      });
      const { unmount } = render(
         <ToolCallDisplay toolCall={searchCall} allSegments={[searchCall]} />
      );

      fireEvent.click(screen.getByRole("button", { name: /search catalog/i }));
      expect(screen.getByText("customer orders tables")).toBeInTheDocument();
      expect(document.querySelector('pre[data-lang="sql"]')).toBeNull();
      unmount();

      const batchCall = makeToolCall({
         toolName: "execute_sql_batch",
         toolArgs: { statements: ["select 1", "select 2"] }
      });
      render(
         <ToolCallDisplay toolCall={batchCall} allSegments={[batchCall]} />
      );

      fireEvent.click(
         screen.getByRole("button", { name: /execute sql batch/i })
      );
      const sqlBlock = document.querySelector('pre[data-lang="sql"]');
      expect(sqlBlock).not.toBeNull();
      expect(sqlBlock?.textContent).toBe("select 1\nselect 2");
   });

   it("does not make a delegation expandable for zero-token usage alone", () => {
      const toolCall = makeToolCall({
         toolName: "delegate_task_to_member",
         toolArgs: {},
         usage: { inputTokens: 0, outputTokens: 0, totalTokens: 0 }
      });

      render(<ToolCallDisplay toolCall={toolCall} allSegments={[toolCall]} />);

      expect(
         screen.getByRole("button", { name: /delegated to sub-agent/i })
      ).toBeDisabled();
   });

   it("shows a formatted duration when the store measured one", () => {
      const toolCall = makeToolCall({
         toolName: "execute_sql",
         result: JSON.stringify({
            type: "sql_validation",
            success: true,
            message: "ok"
         })
      });

      render(
         <ToolCallDisplay
            toolCall={toolCall}
            allSegments={[toolCall]}
            durationMs={1234}
         />
      );

      expect(screen.getByTestId("tool-call-duration")).toHaveTextContent(
         "1.2s"
      );
   });

   it("renders an inline approval card with notebook title and resolves the decision", () => {
      const onResolve = jest.fn();
      const approval: PendingPythonApproval = {
         request: {
            toolCallId: "tool-call-1",
            toolName: "execute_python_code",
            targetType: "notebook",
            code: "print('hello')",
            notebookId: "nb-1",
            blockId: "block-1"
         },
         segmentToolCallId: "tool-call-1",
         resolve: jest.fn()
      };
      const artifacts = [
         {
            id: "artifact-record-1",
            sessionId: "session-1",
            artifactId: "nb-1",
            artifactType: "Notebook",
            title: "Sales Notebook"
         }
      ] as Artifact[];
      const toolCall = makeToolCall({
         status: "started",
         toolArgs: {
            notebook_id: "nb-1",
            block_id: "block-1",
            code: "print('hello')"
         }
      });

      render(
         <ToolCallDisplay
            toolCall={toolCall}
            allSegments={[toolCall]}
            artifacts={artifacts}
            pendingApproval={approval}
            onResolveApproval={onResolve}
         />
      );

      expect(screen.getByTestId("python-approval-card")).toBeInTheDocument();
      expect(screen.getByText("Review Python execution")).toBeInTheDocument();
      expect(screen.getByText("Notebook “Sales Notebook”")).toBeInTheDocument();
      expect(screen.getByText("print('hello')")).toBeInTheDocument();

      fireEvent.click(screen.getByRole("checkbox"));

      fireEvent.click(screen.getByRole("button", { name: "Approve" }));

      expect(onResolve).toHaveBeenCalledWith({
         approved: true,
         autoApproveFutureRuns: true
      });
   });
});
