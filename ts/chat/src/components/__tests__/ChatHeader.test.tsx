/// <reference types="jest" />

import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import type { ChatMessage, ChatSessionModel } from "@kontext-tech/schema";
import ChatHeader from "../ChatHeader";

jest.mock("@kontext-tech/ui", () => ({
   useUiApp: () => ({
      modal: {
         confirm: jest.fn(),
         error: jest.fn()
      }
   })
}));

jest.mock("@kontext-tech/icons", () => {
   const React = jest.requireActual<typeof import("react")>("react");
   const icon = (name: string) => () =>
      React.createElement("span", { "data-testid": name }, name);

   return {
      DeleteOutlined: icon("delete-icon"),
      EditOutlined: icon("edit-icon"),
      HistoryOutlined: icon("history-icon"),
      MoreOutlined: icon("more-icon"),
      PanelLeftCloseOutlined: icon("panel-close-icon"),
      PanelLeftOpenOutlined: icon("panel-open-icon")
   };
});

const makeSession = (
   overrides: Partial<ChatSessionModel> = {}
): ChatSessionModel => ({
   id: "session-1",
   projectId: "project-1",
   sessionName: "Session",
   ownerId: null,
   dateCreated: "2026-05-08T00:00:00Z",
   pythonExecutionApprovalMode: "always_ask",
   isDeleted: false,
   ...overrides
});

const renderHeader = (
   chatSession: ChatSessionModel | null,
   contextWindow?: number | null,
   messages?: ChatMessage[]
) =>
   render(
      <ChatHeader
         displaySessionName="Session"
         chatSession={chatSession}
         messagesCount={messages?.length ?? 1}
         messages={messages}
         hasArtifacts={false}
         isSidebarOpen={false}
         setSidebarOpen={jest.fn()}
         contextWindow={contextWindow}
      />
   );

describe("ChatHeader artifact breadcrumb", () => {
   it("shows the active artifact title only while the artifact panel is open", () => {
      const { rerender } = render(
         <ChatHeader
            displaySessionName="Session"
            chatSession={null}
            messagesCount={1}
            hasArtifacts={true}
            isSidebarOpen={true}
            activeArtifactTitle="Revenue by country"
            setSidebarOpen={jest.fn()}
         />
      );

      expect(
         screen.getByTestId("chat-header-active-artifact")
      ).toHaveTextContent("Revenue by country");
      expect(screen.getByText("›")).toBeInTheDocument();

      rerender(
         <ChatHeader
            displaySessionName="Session"
            chatSession={null}
            messagesCount={1}
            hasArtifacts={true}
            isSidebarOpen={false}
            activeArtifactTitle="Revenue by country"
            setSidebarOpen={jest.fn()}
         />
      );

      expect(
         screen.queryByTestId("chat-header-active-artifact")
      ).not.toBeInTheDocument();
   });
});

describe("ChatHeader context usage", () => {
   it("shows context percentage and full breakdown on hover", async () => {
      renderHeader(
         makeSession({
            tokensInbound: 12_400,
            tokensOutbound: 3_100,
            contextTokens: 241_200,
            lastTurnTokensInbound: 2_500,
            lastTurnTokensOutbound: 400
         }),
         500_000
      );

      const trigger = screen.getByTestId("chat-context-usage");
      expect(trigger).toHaveTextContent("48%");

      fireEvent.mouseEnter(trigger);

      const details = await screen.findByTestId("chat-context-details");
      expect(details).toHaveTextContent("48% used");
      expect(details).toHaveTextContent("241.2K / 500K");
      expect(screen.getByTestId("context-session-total")).toHaveTextContent(
         "12.4K in · 3.1K out"
      );
      expect(screen.getByTestId("context-last-turn")).toHaveTextContent(
         "2.5K in · 400 out"
      );
      expect(screen.queryByTestId("context-remaining")).not.toBeInTheDocument();
   });

   it("distinguishes the final-call context from the full last-turn usage", async () => {
      renderHeader(
         makeSession({
            tokensInbound: 112_101,
            tokensOutbound: 10_479,
            contextTokens: 7_250,
            lastTurnTokensInbound: 14_372,
            lastTurnTokensOutbound: 1_999
         }),
         1_048_576
      );

      const trigger = screen.getByTestId("chat-context-usage");
      expect(trigger).toHaveTextContent("0.7%");

      fireEvent.mouseEnter(trigger);

      const details = await screen.findByTestId("chat-context-details");
      expect(details).toHaveTextContent("0.7% used");
      expect(details).toHaveTextContent("7.3K / 1M");
      expect(details).toHaveTextContent("Latest call (prompt + reply)");
      expect(details).toHaveTextContent("Last turn");
      expect(screen.getByTestId("context-last-turn")).toHaveTextContent(
         "14.4K in · 2K out"
      );
   });

   it("shows sub-agent usage separately from the coordinator context", async () => {
      renderHeader(
         makeSession({
            tokensInbound: 45_482,
            tokensOutbound: 3_943,
            contextTokens: 3_559,
            lastTurnTokensInbound: 5_313,
            lastTurnTokensOutbound: 763
         }),
         1_048_576,
         [
            {
               id: "assistant-1",
               type: "assistant",
               status: "completed",
               segments: [
                  {
                     segmentType: "tool_call",
                     toolCallId: "delegation-1",
                     toolName: "delegate_task_to_member",
                     agentName: "SQL Agent",
                     usage: {
                        inputTokens: 40_169,
                        outputTokens: 3_180,
                        totalTokens: 43_349
                     }
                  }
               ]
            } as ChatMessage
         ]
      );

      fireEvent.mouseEnter(screen.getByTestId("chat-context-usage"));

      const subAgents = await screen.findByTestId("context-sub-agents");
      expect(subAgents).toHaveTextContent("Sub-agents (session)");
      expect(subAgents).toHaveTextContent(/SQL Agent/);
      expect(subAgents).toHaveTextContent("40.2K in · 3.2K out");
   });

   it("shows cache hits for the session and latest turn", async () => {
      renderHeader(
         makeSession({
            tokensInbound: 12_400,
            tokensOutbound: 3_100,
            cacheReadTokens: 6_200,
            lastTurnCacheReadTokens: 1_200,
            lastTurnTokensInbound: 2_500,
            lastTurnTokensOutbound: 400,
            contextTokens: 2_900
         }),
         500_000,
         [
            {
               id: "assistant-1",
               type: "assistant",
               status: "completed",
               segments: [
                  {
                     segmentType: "tool_call",
                     toolCallId: "delegation-1",
                     toolName: "delegate_task_to_member",
                     agentName: "SQL Agent",
                     usage: {
                        inputTokens: 1_000,
                        outputTokens: 100,
                        cacheReadTokens: 400,
                        totalTokens: 1_100
                     }
                  }
               ]
            } as ChatMessage
         ]
      );

      fireEvent.mouseEnter(screen.getByTestId("chat-context-usage"));

      expect(await screen.findByTestId("context-cache-hit")).toHaveTextContent(
         "6.2K (50%)"
      );
      expect(screen.getByTestId("context-last-turn-cache")).toHaveTextContent(
         "1.2K (48%)"
      );
      expect(screen.getByTestId("context-sub-agent-usage")).toHaveTextContent(
         "400 (40%) cached"
      );

      const details = screen.getByTestId("chat-context-details");
      const labels = [
         "Last turn",
         "Last turn cache",
         "Sub-agents (session)",
         "Session total",
         "Cache hit"
      ];
      const positions = labels.map((label) =>
         (details.textContent ?? "").indexOf(label)
      );
      expect(positions.every((position) => position >= 0)).toBe(true);
      expect(new Set(positions).size).toBe(labels.length);
      expect(positions).toEqual([...positions].sort((a, b) => a - b));
   });

   it("falls back to token totals when the context window is unknown", () => {
      renderHeader(
         makeSession({
            tokensInbound: 12_400,
            tokensOutbound: 3_100,
            contextTokens: 5_000
         }),
         null
      );

      expect(screen.getByTestId("chat-context-usage")).toHaveTextContent(
         "12.4K in · 3.1K out"
      );
   });

   it("hides the meter when the session has no usage", () => {
      renderHeader(
         makeSession({ tokensInbound: null, tokensOutbound: null }),
         500_000
      );

      expect(
         screen.queryByTestId("chat-context-usage")
      ).not.toBeInTheDocument();
   });

   it("hides the meter for sessions without reported usage", () => {
      renderHeader(makeSession(), 500_000);

      expect(
         screen.queryByTestId("chat-context-usage")
      ).not.toBeInTheDocument();
   });
});
