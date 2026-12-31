import { LoadingSpinner } from "@kontext-tech/ui";
import type { Artifact } from "@kontext-tech/schema";
import React from "react";
import type { ChatMessage } from "../types/chat";
import ChatMessageList from "./ChatMessageList";
import ChatWelcome from "./ChatWelcome";
import type { MarkdownImageBlobResolver } from "./MarkdownRenderer";

export interface ChatMessagesViewProps {
   messages: ChatMessage[];
   isMessagesLoading?: boolean;
   ownerId?: string;
   resolveImageBlob?: MarkdownImageBlobResolver;
   artifacts?: readonly Artifact[];
   onOpenArtifact?: (artifactId: string) => void;
   renderAssistantFooterActions?: (
      message: ChatMessage,
      context: { isLast: boolean }
   ) => React.ReactNode;
}

const ChatMessagesView: React.FC<ChatMessagesViewProps> = ({
   messages,
   isMessagesLoading,
   ownerId,
   resolveImageBlob,
   artifacts,
   onOpenArtifact,
   renderAssistantFooterActions
}) => {
   return (
      <div
         className="chat-messages-container"
         style={{
            flex: 1,
            padding: "16px 24px",
            height: "100%",
            display: "flex",
            flexDirection: "column",
            overflowY: "auto",
            overflowX: "hidden"
         }}
      >
         {isMessagesLoading && messages.length === 0 ? (
            <div
               style={{
                  display: "flex",
                  justifyContent: "center",
                  alignItems: "center",
                  height: 240
               }}
            >
               <LoadingSpinner />
            </div>
         ) : (
            <>
               <ChatMessageList
                  messages={messages}
                  ownerId={ownerId}
                  resolveImageBlob={resolveImageBlob}
                  artifacts={artifacts}
                  onOpenArtifact={onOpenArtifact}
                  renderAssistantFooterActions={renderAssistantFooterActions}
               />
               {messages.length <= 0 && (
                  <div
                     style={{
                        maxWidth: "800px",
                        margin: "0 auto",
                        width: "100%"
                     }}
                  >
                     <ChatWelcome />
                  </div>
               )}
            </>
         )}
      </div>
   );
};

export default ChatMessagesView;
