import PageContainer from "@/components/layout/PageContainer";
import { useRoute } from "@/hooks/useRoute";
import { RouteNames } from "@/types";
import { ChatSessionList, useChatSessionStore } from "@kontext-tech/chat";
import { PAGE_SIZE_OPTIONS } from "@kontext-tech/common";
import { PlusOutlined } from "@kontext-tech/icons";
import { useUserStore } from "@kontext-tech/identity";
import { useTranslation } from "@kontext-tech/i18n";
import { useProject } from "@kontext-tech/project";
import { useIsLocalMode } from "@kontext-tech/common";
import { type ChatSessionModel, type ProjectModel } from "@kontext-tech/schema";
import { DebouncedSearch, LoadingSpinner, useUiApp } from "@kontext-tech/ui";
import { Button, Empty, Flex, Pagination, Space } from "antd";
import dayjs from "dayjs";
import relativeTime from "dayjs/plugin/relativeTime";
import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";

dayjs.extend(relativeTime);

const ChatSessionListPageInternal = ({
   project
}: {
   project: ProjectModel;
}) => {
   const { getProjectChatSessionDetailPath, getRoutePath } = useRoute();
   const navigate = useNavigate();
   const { message, modal } = useUiApp();
   const { t } = useTranslation("chat");
   const isLocalMode = useIsLocalMode();
   const [sessions, setSessions] = useState<ChatSessionModel[]>([]);
   const [isLoading, setIsLoading] = useState(true);
   const [pageIndex, setPageIndex] = useState(1);
   const [pageSize, setPageSize] = useState(10);
   const [total, setTotal] = useState(0);
   const [filter, setFilter] = useState("");

   const deleteChatSession = useChatSessionStore(
      (state) => state.deleteChatSession
   );
   const getFilteredChatSessions = useChatSessionStore(
      (state) => state.getFilteredChatSessions
   );
   const chatService = useChatSessionStore((state) => state.chatService);
   const tokens = useUserStore((state) => state.tokens);
   const authContext = useMemo(
      () => ({
         accessToken: tokens?.accessToken
      }),
      [tokens?.accessToken]
   );

   const fetchSessions = useCallback(async () => {
      if (!project.id) return;
      if (!authContext.accessToken) return;
      if (!chatService) return; // store service is initialized by ChatSessionStoreProvider

      setIsLoading(true);
      try {
         const result = await getFilteredChatSessions(
            filter || undefined,
            pageIndex,
            pageSize
         );
         if (result.succeed && result.data) {
            setSessions(result.data.items);
            setTotal(result.data.totalCount || 0);
         }
      } catch (error) {
         console.error("Failed to fetch chats", error);
      } finally {
         setIsLoading(false);
      }
   }, [
      project,
      authContext,
      chatService,
      getFilteredChatSessions,
      filter,
      pageIndex,
      pageSize
   ]);

   useEffect(() => {
      const timeoutId = window.setTimeout(() => {
         void fetchSessions();
      }, 0);

      return () => window.clearTimeout(timeoutId);
   }, [fetchSessions]);

   const handleDelete = (session: ChatSessionModel) => {
      modal.confirm({
         title: t("sessionList.deleteChat"),
         content: t("sessionList.deleteConfirm", {
            name: session.sessionName || t("sessionList.untitled")
         }),
         okText: t("actions.delete"),
         okType: "danger",
         cancelText: t("actions.cancel"),
         onOk: async () => {
            const success = await deleteChatSession(session.id);
            if (success) {
               message.success(t("sessionList.chatDeleted"));
               fetchSessions();
            } else {
               message.error(t("errors.failedDeleteChat"));
            }
         }
      });
   };

   const handleOpenSession = (session: ChatSessionModel) => {
      const path = getProjectChatSessionDetailPath(
         project,
         session.id,
         session.sessionName
      );
      navigate(path);
   };

   return (
      <PageContainer
         title={t("sessionList.title")}
         routeName={RouteNames.PROJECT_CHAT_SESSIONS}
         project={project}
         showBreadcrumb={false}
         actions={
            <Space>
               <DebouncedSearch
                  placeholder={t("sessionList.searchPlaceholder")}
                  onSearch={(value) => {
                     setFilter(value);
                     setPageIndex(1);
                  }}
                  style={{ width: 250 }}
               />
               <Button
                  type="primary"
                  icon={<PlusOutlined />}
                  onClick={() =>
                     navigate(getRoutePath(RouteNames.PROJECT, project))
                  }
               >
                  {t("actions.newChat")}
               </Button>
            </Space>
         }
      >
         <Flex vertical gap="middle">
            {isLoading ? (
               <LoadingSpinner style={{ minHeight: 200 }} />
            ) : sessions.length > 0 ? (
               <>
                  <ChatSessionList
                     sessions={sessions}
                     onOpen={handleOpenSession}
                     onDelete={handleDelete}
                     projects={[project]}
                     showProjectName={false}
                     showAvatar={!isLocalMode}
                     showAgentInfo={false}
                  />
                  <Flex justify="end">
                     <Pagination
                        current={pageIndex}
                        pageSize={pageSize}
                        total={total}
                        showSizeChanger
                        pageSizeOptions={PAGE_SIZE_OPTIONS}
                        onChange={(page, size) => {
                           if (size) setPageSize(size);
                           setPageIndex(page);
                        }}
                        onShowSizeChange={(current, size) => {
                           setPageSize(size);
                           setPageIndex(current);
                        }}
                     />
                  </Flex>
               </>
            ) : (
               <Empty description={t("sessionList.noChats")} />
            )}
         </Flex>
      </PageContainer>
   );
};

const ChatSessionListPage = () => {
   const { currentProject, isProjectLoading } = useProject();
   const { t } = useTranslation("chat");

   if (isProjectLoading) {
      return (
         <PageContainer
            title={t("sessionList.loading")}
            routeName={RouteNames.PROJECT_CHAT_SESSIONS}
         >
            <LoadingSpinner style={{ minHeight: 200 }} />
         </PageContainer>
      );
   }

   if (!currentProject) {
      return null;
   }

   return <ChatSessionListPageInternal project={currentProject} />;
};

export default ChatSessionListPage;
