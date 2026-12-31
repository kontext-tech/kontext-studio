/// <reference types="jest" />

import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import type { ChatMessageSegment } from "../../types/chat";
import MessageSegmentsDisplay from "../MessageSegmentsDisplay";

jest.mock("../../stores/chatSessionStore", () => {
   const state = {
      isLoading: false,
      pendingPythonApproval: null as Record<string, unknown> | null,
      resolvePythonExecutionApproval: jest.fn(),
      toolCallDurations: {} as Record<string, number>
   };
   return {
      __mockState: state,
      useChatSessionStore: (selector: (storeState: typeof state) => unknown) =>
         selector(state)
   };
});

jest.mock("@ant-design/x", () => {
   const React = jest.requireActual<typeof import("react")>("react");

   return {
      CodeHighlighter: ({ children }: { children: React.ReactNode }) =>
         React.createElement("pre", null, children),
      Think: ({
         title,
         loading,
         expanded,
         onExpand,
         children
      }: {
         title: React.ReactNode;
         loading?: boolean;
         expanded?: boolean;
         onExpand?: (nextExpanded: boolean) => void;
         children?: React.ReactNode;
      }) =>
         React.createElement(
            "div",
            {
               "data-testid": "think",
               "data-loading": String(Boolean(loading)),
               "data-expanded": String(Boolean(expanded))
            },
            React.createElement(
               "button",
               {
                  type: "button",
                  onClick: () => onExpand?.(!expanded)
               },
               title
            ),
            expanded
               ? React.createElement(
                    "div",
                    { "data-testid": "think-content" },
                    children
                 )
               : null
         )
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
      SparklesOutlined: () =>
         React.createElement(StubIcon, { "data-testid": "sparkles-icon" }),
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

const storeMock = jest.requireMock("../../stores/chatSessionStore") as {
   __mockState: {
      isLoading: boolean;
      pendingPythonApproval: Record<string, unknown> | null;
      resolvePythonExecutionApproval: jest.Mock;
   };
};

const textSegment = (content: string): ChatMessageSegment =>
   ({
      segmentType: "text",
      content,
      cid: null,
      parentId: null
   }) as ChatMessageSegment;

const reasoningSegment = (content: string): ChatMessageSegment =>
   ({
      segmentType: "reasoning",
      content,
      cid: null,
      parentId: null
   }) as ChatMessageSegment;

const toolCallSegment = (
   toolCallId: string,
   status: "started" | "completed" | "error" = "completed"
): ChatMessageSegment =>
   ({
      segmentType: "tool_call",
      cid: toolCallId,
      parentId: null,
      toolCallId,
      toolName: "execute_sql",
      toolArgs: {},
      toolCallError: null,
      result: null,
      status,
      error: null
   }) as ChatMessageSegment;

describe("MessageSegmentsDisplay", () => {
   beforeEach(() => {
      storeMock.__mockState.isLoading = false;
      storeMock.__mockState.pendingPythonApproval = null;
      storeMock.__mockState.resolvePythonExecutionApproval.mockClear();
   });

   it("renders reasoning inline in segment order and collapses it when complete", () => {
      const segments = [
         reasoningSegment("first thought"),
         textSegment("First answer"),
         reasoningSegment("second thought"),
         textSegment("Second answer")
      ];

      const { container } = render(
         <MessageSegmentsDisplay segments={segments} status="completed" />
      );

      const nodes = Array.from(
         container.querySelectorAll(
            "[data-testid='think'], [data-testid='markdown-renderer']"
         )
      );
      expect(nodes.map((node) => node.getAttribute("data-testid"))).toEqual([
         "think",
         "markdown-renderer",
         "think",
         "markdown-renderer"
      ]);
      const thinkBlocks = screen.getAllByTestId("think");
      expect(thinkBlocks).toHaveLength(2);
      for (const block of thinkBlocks) {
         expect(block).toHaveAttribute("data-expanded", "false");
      }
      expect(screen.getAllByRole("button", { name: "Reasoning" })).toHaveLength(
         2
      );
      expect(screen.queryByText("first thought")).toBeNull();
      expect(screen.getByText("First answer")).toBeInTheDocument();
      expect(screen.getByText("Second answer")).toBeInTheDocument();
   });

   it("keeps active reasoning open while streaming and auto-collapses on completion", async () => {
      const segments = [textSegment("Intro"), reasoningSegment("live thought")];

      const { rerender } = render(
         <MessageSegmentsDisplay
            segments={segments}
            status="streaming"
            isLast
         />
      );

      expect(screen.getByTestId("think")).toHaveAttribute(
         "data-expanded",
         "true"
      );
      expect(screen.getByTestId("think")).toHaveAttribute(
         "data-loading",
         "true"
      );
      expect(
         screen.getByRole("button", { name: "Thinking..." })
      ).toBeInTheDocument();
      expect(screen.getByText("live thought")).toBeInTheDocument();
      expect(screen.queryByText("Working...")).toBeNull();

      rerender(
         <MessageSegmentsDisplay
            segments={segments}
            status="completed"
            isLast
         />
      );

      await waitFor(() =>
         expect(screen.getByTestId("think")).toHaveAttribute(
            "data-expanded",
            "false"
         )
      );
      expect(screen.getByTestId("think")).toHaveAttribute(
         "data-loading",
         "false"
      );
      expect(
         screen.getByRole("button", { name: "Reasoning" })
      ).toBeInTheDocument();

      fireEvent.click(screen.getByRole("button", { name: "Reasoning" }));
      expect(screen.getByTestId("think")).toHaveAttribute(
         "data-expanded",
         "true"
      );
      expect(screen.getByText("live thought")).toBeInTheDocument();
   });

   it("groups consecutive completed tool calls into one collapsible row", () => {
      const segments = [
         toolCallSegment("call-1"),
         toolCallSegment("call-2"),
         toolCallSegment("call-3")
      ];

      render(
         <MessageSegmentsDisplay
            segments={segments}
            status="completed"
            isLast
         />
      );

      const groupButton = screen.getByRole("button", {
         name: /ran 3 tool calls/i
      });
      expect(groupButton).toBeInTheDocument();
      expect(screen.queryByText("Execute Sql")).toBeNull();

      fireEvent.click(groupButton);

      expect(
         screen.getAllByRole("button", { name: /execute sql/i })
      ).toHaveLength(3);
   });

   it("does not group running tool calls", () => {
      const segments = [
         toolCallSegment("call-1", "completed"),
         toolCallSegment("call-2", "started")
      ];

      render(
         <MessageSegmentsDisplay
            segments={segments}
            status="streaming"
            isLast
         />
      );

      expect(screen.queryByRole("button", { name: /tool call/i })).toBeNull();
      expect(
         screen.getAllByRole("button", { name: /execute sql/i })
      ).toHaveLength(2);
      expect(screen.queryByText("Working...")).toBeNull();
   });

   it("shows a single working indicator when no tool or reasoning is active", () => {
      const { rerender } = render(
         <MessageSegmentsDisplay segments={[]} status="loading" isLast />
      );

      expect(screen.getByText("Working...")).toBeInTheDocument();

      rerender(
         <MessageSegmentsDisplay
            segments={[toolCallSegment("call-1", "started")]}
            status="streaming"
            isLast
         />
      );

      expect(screen.queryByText("Working...")).toBeNull();
   });

   it("renders the inline approval card on the matching pending tool call", () => {
      storeMock.__mockState.pendingPythonApproval = {
         request: {
            toolCallId: "call-1",
            toolName: "execute_python_code",
            targetType: "session",
            code: "print(1)"
         },
         segmentToolCallId: "call-1",
         resolve: jest.fn()
      };

      render(
         <MessageSegmentsDisplay
            segments={[toolCallSegment("call-1", "started")]}
            status="streaming"
            isLast
         />
      );

      expect(screen.getByTestId("python-approval-card")).toBeInTheDocument();
      fireEvent.click(screen.getByRole("button", { name: "Reject" }));
      expect(
         storeMock.__mockState.resolvePythonExecutionApproval
      ).toHaveBeenCalledWith({
         approved: false,
         reason: "Python execution rejected by user."
      });
   });
});
