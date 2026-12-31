/// <reference types="jest" />

import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { ArtifactType, type ChatSessionModel } from "@kontext-tech/schema";
import ArtifactsSidebar from "../ArtifactsSidebar";
import { useChatSessionStore } from "../../stores/chatSessionStore";

jest.mock("../../stores/chatSessionStore", () => {
   const { create } = jest.requireActual<typeof import("zustand")>("zustand");

   const useChatSessionStore = create<{
      activeArtifactId: string | null;
      chatSession: ChatSessionModel | null;
      setActiveArtifact: (artifactId: string | null) => void;
      reset: () => void;
   }>((set) => ({
      activeArtifactId: null,
      chatSession: null,
      setActiveArtifact: (activeArtifactId) => set({ activeArtifactId }),
      reset: () =>
         set({
            activeArtifactId: null,
            chatSession: null
         })
   }));

   return { useChatSessionStore };
});

jest.mock("@kontext-tech/icons", () => {
   const React = jest.requireActual<typeof import("react")>("react");

   const Icon = ({ name }: { name: string }) =>
      React.createElement("span", { "data-testid": name }, name);

   return {
      CloseOutlined: () => React.createElement(Icon, { name: "close-icon" }),
      DownOutlined: () => React.createElement(Icon, { name: "down-icon" }),
      RightOutlined: () => React.createElement(Icon, { name: "right-icon" }),
      PanelLeftCloseOutlined: () =>
         React.createElement(Icon, { name: "panel-close-icon" }),
      FileChartLineOutlined: () =>
         React.createElement(Icon, { name: "chart-icon" }),
      FileImageOutlined: () =>
         React.createElement(Icon, { name: "image-icon" }),
      FileTextOutlined: () => React.createElement(Icon, { name: "file-icon" }),
      NotebookOutlined: () =>
         React.createElement(Icon, { name: "notebook-icon" }),
      TableOutlined: () => React.createElement(Icon, { name: "table-icon" })
   };
});

jest.mock("antd", () => {
   const React = jest.requireActual<typeof import("react")>("react");

   const Button = ({
      children,
      onClick,
      icon,
      title,
      ...props
   }: React.ButtonHTMLAttributes<HTMLButtonElement> & {
      icon?: React.ReactNode;
   }) =>
      React.createElement(
         "button",
         {
            "type": "button",
            onClick,
            "aria-label": title || (children ? undefined : "icon-button"),
            title,
            ...props
         },
         icon,
         children
      );

   const Card = ({ children }: { children: React.ReactNode }) =>
      React.createElement("div", null, children);

   const Flex = ({ children }: { children: React.ReactNode }) =>
      React.createElement("div", null, children);

   return {
      Button,
      Card,
      Flex,
      theme: {
         useToken: () => ({
            token: {
               colorText: "#000",
               colorTextSecondary: "#666",
               colorFillSecondary: "#f5f5f5",
               colorFillTertiary: "#fafafa",
               colorBorderSecondary: "#d9d9d9",
               borderRadiusSM: 4,
               fontSize: 14,
               fontSizeSM: 12,
               paddingXS: 8
            }
         })
      },
      Typography: {
         Text: ({
            children,
            ...props
         }: React.HTMLAttributes<HTMLSpanElement> & {
            children: React.ReactNode;
         }) => React.createElement("span", props, children)
      }
   };
});

const makeArtifact = (
   artifactId: string,
   artifactType: ArtifactType,
   title: string
) => ({
   id: artifactId,
   sessionId: "11111111-1111-1111-1111-111111111111",
   artifactId,
   artifactType,
   title,
   meta: {},
   createdAt: "2026-01-01T00:00:00Z",
   updatedAt: "2026-01-01T00:00:00Z"
});

describe("ArtifactsSidebar", () => {
   beforeEach(() => {
      useChatSessionStore.getState().reset();
   });

   it("renders the empty state when there are no artifacts", () => {
      render(
         <ArtifactsSidebar
            artifacts={[]}
            renderArtifactContent={() => <div>unused</div>}
         />
      );

      expect(screen.getByText(/No artifacts yet/i)).toBeInTheDocument();
   });

   it("initializes and switches the active artifact through the shared store", async () => {
      const artifacts = [
         makeArtifact("artifact-1", ArtifactType.Notebook, "Notebook"),
         makeArtifact("artifact-2", ArtifactType.Chart, "Chart")
      ];

      render(
         <ArtifactsSidebar
            artifacts={artifacts}
            renderArtifactContent={({ artifact }) => (
               <div>{`content-${artifact.artifactId}`}</div>
            )}
         />
      );

      await waitFor(() => {
         expect(useChatSessionStore.getState().activeArtifactId).toBe(
            "artifact-1"
         );
      });

      expect(screen.getByText("content-artifact-1")).toBeInTheDocument();
      expect(
         screen.getByTestId("artifact-panel-active-title")
      ).toHaveTextContent("Notebook");

      fireEvent.click(screen.getByTitle("Chart"));

      expect(useChatSessionStore.getState().activeArtifactId).toBe(
         "artifact-2"
      );
      expect(screen.getByText("content-artifact-2")).toBeInTheDocument();
      expect(
         screen.getByTestId("artifact-panel-active-title")
      ).toHaveTextContent("Chart");
   });

   it("groups artifacts by type and lets groups collapse", () => {
      const artifacts = [
         makeArtifact("chart-1", ArtifactType.Chart, "Revenue"),
         makeArtifact("chart-2", ArtifactType.Chart, "Monthly revenue"),
         makeArtifact("table-1", ArtifactType.DataTable, "Orders"),
         makeArtifact("table-2", ArtifactType.DataTable, "Customers"),
         makeArtifact("table-3", ArtifactType.DataTable, "Invoices")
      ];

      render(
         <ArtifactsSidebar
            artifacts={artifacts}
            renderArtifactContent={() => <div>content</div>}
         />
      );

      expect(
         screen.getByRole("button", { name: /Chart 2/i })
      ).toBeInTheDocument();
      expect(
         screen.getByRole("button", { name: /Data Table 3/i })
      ).toBeInTheDocument();
      expect(screen.getByTitle("Orders")).toBeInTheDocument();

      fireEvent.click(screen.getByRole("button", { name: /Data Table 3/i }));

      expect(screen.queryByTitle("Orders")).toBeNull();
      expect(
         screen.getByRole("button", { name: /Revenue/ })
      ).toBeInTheDocument();

      fireEvent.click(screen.getByRole("button", { name: /Data Table 3/i }));

      expect(screen.getByTitle("Orders")).toBeInTheDocument();
   });

   it("updates the shown title without renaming the chat session", async () => {
      useChatSessionStore.setState({
         chatSession: {
            id: "session-1",
            sessionName: "Chat - Untitled"
         } as ChatSessionModel
      });

      render(
         <ArtifactsSidebar
            artifacts={[
               makeArtifact("artifact-1", ArtifactType.Notebook, "Notebook")
            ]}
            renderArtifactContent={({ onTitleChange }) => (
               <button
                  type="button"
                  onClick={() => onTitleChange("Renamed Notebook")}
               >
                  Rename
               </button>
            )}
         />
      );

      fireEvent.click(screen.getByRole("button", { name: "Rename" }));

      expect(
         await screen.findByTestId("artifact-panel-active-title")
      ).toHaveTextContent("Renamed Notebook");
      expect(screen.getAllByTitle("Renamed Notebook")).toHaveLength(2);
      expect(useChatSessionStore.getState().chatSession?.sessionName).toBe(
         "Chat - Untitled"
      );
   });

   it("calls onRemoveArtifact for the matching artifact", () => {
      const onRemoveArtifact = jest.fn();

      render(
         <ArtifactsSidebar
            artifacts={[
               makeArtifact("artifact-1", ArtifactType.Notebook, "Notebook")
            ]}
            onRemoveArtifact={onRemoveArtifact}
            renderArtifactContent={() => <div>content</div>}
         />
      );

      fireEvent.click(screen.getByRole("button", { name: "Remove from chat" }));

      expect(onRemoveArtifact).toHaveBeenCalledWith("artifact-1");
   });
});
