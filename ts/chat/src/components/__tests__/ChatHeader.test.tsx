/// <reference types="jest" />

import React from "react";
import { render, screen } from "@testing-library/react";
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

const renderHeader = (chatSession: ChatSessionModel | null) =>
   render(
      <ChatHeader
         displaySessionName="Session"
         chatSession={chatSession}
         messagesCount={1}
         hasArtifacts={false}
         isSidebarOpen={false}
         setSidebarOpen={jest.fn()}
      />
   );

describe("ChatHeader token usage", () => {
   it("shows formatted session token totals", () => {
      renderHeader(
         makeSession({ tokensInbound: 12_400, tokensOutbound: 3_100 })
      );

      expect(screen.getByTestId("chat-token-usage")).toHaveTextContent(
         "12.4K in · 3.1K out"
      );
   });

   it("hides the token stat when the session has no usage", () => {
      renderHeader(makeSession({ tokensInbound: null, tokensOutbound: null }));

      expect(screen.queryByTestId("chat-token-usage")).not.toBeInTheDocument();
   });

   it("hides the token stat for sessions without reported usage", () => {
      renderHeader(makeSession());

      expect(screen.queryByTestId("chat-token-usage")).not.toBeInTheDocument();
   });
});
