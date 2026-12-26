/// <reference types="jest" />

import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import type { ChatSessionModel } from "@kontext-tech/schema";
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
   contextWindow?: number | null
) =>
   render(
      <ChatHeader
         displaySessionName="Session"
         chatSession={chatSession}
         messagesCount={1}
         hasArtifacts={false}
         isSidebarOpen={false}
         setSidebarOpen={jest.fn()}
         contextWindow={contextWindow}
      />
   );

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
      expect(screen.getByTestId("context-remaining")).toHaveTextContent(
         "258.8K tokens"
      );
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
