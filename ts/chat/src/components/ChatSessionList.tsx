import { DeleteOutlined } from "@kontext-tech/icons";
import { useTranslation } from "@kontext-tech/i18n";
import { UserAvatarById } from "@kontext-tech/identity";
import { type ChatSessionModel, type ProjectModel } from "@kontext-tech/schema";
import { LoadingSpinner } from "@kontext-tech/ui";
import { Button, Empty, Flex, Space, Tooltip, Typography, theme } from "antd";
import dayjs from "dayjs";
import relativeTime from "dayjs/plugin/relativeTime";
import React from "react";

const { Text } = Typography;
dayjs.extend(relativeTime);

export interface ChatSessionListProps {
   sessions: ChatSessionModel[];
   onOpen: (session: ChatSessionModel) => void;
   onDelete?: (session: ChatSessionModel) => void;
   projects?: ProjectModel[];
   isLoading?: boolean;
   emptyDescription?: string;
   showProjectName?: boolean;
   showAvatar?: boolean;
   showAgentInfo?: boolean;
}

const ChatSessionList: React.FC<ChatSessionListProps> = ({
   sessions,
   onOpen,
   onDelete,
   projects = [],
   isLoading = false,
   emptyDescription,
   showProjectName = true,
   showAvatar = false,
   showAgentInfo = false
}) => {
   const { token } = theme.useToken();
   const { t } = useTranslation("chat");

   if (isLoading) {
      return <LoadingSpinner style={{ padding: "40px" }} />;
   }

   if (sessions.length === 0) {
      return <Empty description={emptyDescription ?? t("sessionList.empty")} />;
   }

   return (
      <Flex vertical gap="small">
         {sessions.map((session) => {
            const project = projects.find((p) => p.id === session.projectId);
            return (
               <Flex
                  key={session.id}
                  align="center"
                  justify="space-between"
                  style={{
                     padding: "12px 16px",
                     cursor: "pointer",
                     borderRadius: token.borderRadiusLG,
                     transition: "background 0.3s"
                  }}
                  className="hover-bg"
                  onClick={() => onOpen(session)}
                  onMouseEnter={(e) =>
                     (e.currentTarget.style.backgroundColor =
                        token.colorFillAlter)
                  }
                  onMouseLeave={(e) =>
                     (e.currentTarget.style.backgroundColor = "transparent")
                  }
               >
                  <Flex align="center" gap="middle">
                     {showAvatar && (
                        <UserAvatarById userId={session.ownerId || ""} />
                     )}
                     <Flex vertical>
                        <Space>
                           <Text strong>
                              {session.sessionName || t("sessionList.untitled")}
                           </Text>
                           {showAgentInfo && (
                              <Text type="secondary" style={{ fontSize: 12 }}>
                                 {t("sessionList.assistant")}
                              </Text>
                           )}
                        </Space>
                        <Text type="secondary" style={{ fontSize: "12px" }}>
                           {showProjectName && (
                              <>
                                 {project?.projectName ||
                                    t("sessionList.unknownProject")}{" "}
                                 •{" "}
                              </>
                           )}
                           {dayjs(
                              session.dateModified || session.dateCreated
                           ).fromNow()}
                        </Text>
                     </Flex>
                  </Flex>
                  <Flex gap="small">
                     {!onDelete && (
                        <Button
                           type="link"
                           onClick={(e) => {
                              e.stopPropagation();
                              onOpen(session);
                           }}
                        >
                           {t("actions.open")}
                        </Button>
                     )}
                     {onDelete && (
                        <Tooltip title={t("sessionList.deleteChat")}>
                           <Button
                              type="text"
                              danger
                              icon={<DeleteOutlined />}
                              onClick={(e) => {
                                 e.stopPropagation();
                                 onDelete(session);
                              }}
                           />
                        </Tooltip>
                     )}
                  </Flex>
               </Flex>
            );
         })}
      </Flex>
   );
};

export default ChatSessionList;
