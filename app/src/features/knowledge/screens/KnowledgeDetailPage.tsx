import PageContainer from "@/components/layout/SeoPageContainer";
import ConceptEditorModal from "@/features/knowledge/components/ConceptEditorModal";
import ConceptStatusTag from "@/features/knowledge/components/ConceptStatusTag";
import ConceptTrustTag from "@/features/knowledge/components/ConceptTrustTag";
import {
   useDeleteConcept,
   useKnowledgeConcept,
   useVerifyConcept
} from "@/features/knowledge/hooks/useKnowledge";
import {
   formatActor,
   formatConceptDate,
   getConceptTitle,
   getGeneratedBy,
   getTrustTierPresentation,
   getVerificationEvents,
   isStale,
   isVerificationCurrent,
   resolveConceptLinks,
   resolveConceptTarget
} from "@/features/knowledge/utils/conceptPresentation";
import { useRoute } from "@/hooks/useRoute";
import { RouteNames } from "@/types";
import { MarkdownRenderer } from "@kontext-tech/chat";
import { useTranslation } from "@kontext-tech/i18n";
import {
   CheckOutlined,
   DeleteOutlined,
   EditOutlined
} from "@kontext-tech/icons";
import { useProject } from "@kontext-tech/project";
import { LoadingSpinner, useUiApp } from "@kontext-tech/ui";
import {
   Alert,
   Button,
   Card,
   Descriptions,
   Divider,
   Empty,
   Flex,
   Space,
   Tag,
   Typography
} from "antd";
import { useMemo, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";

const KnowledgeDetailPage = () => {
   const { t } = useTranslation("knowledge");
   const params = useParams<{ "*": string }>();
   const conceptId = params["*"];
   const { currentProject } = useProject();
   const projectId = currentProject?.id;
   const navigate = useNavigate();
   const { message, modal } = useUiApp();
   const { getKnowledgePath, getKnowledgeDetailPath } = useRoute();

   const [editorOpen, setEditorOpen] = useState(false);
   const conceptQuery = useKnowledgeConcept(projectId, conceptId);
   const deleteConcept = useDeleteConcept(projectId);
   const verifyConcept = useVerifyConcept(projectId);

   const concept = conceptQuery.data;

   const bodyMarkdown = useMemo(() => {
      if (!concept?.body) {
         return "";
      }
      // Link resolution needs no concept list: a target that does not exist
      // yet opens the concept page's "not found" state instead.
      return resolveConceptLinks(concept.body, concept.id || "", (targetId) =>
         currentProject
            ? getKnowledgeDetailPath(currentProject, targetId)
            : null
      );
   }, [concept, currentProject, getKnowledgeDetailPath]);

   const handleVerify = async () => {
      if (!concept?.id) {
         return;
      }
      try {
         await verifyConcept.mutateAsync({ conceptId: concept.id });
         message.success(t("detail.verifiedSuccess"));
      } catch (error) {
         message.error(
            error instanceof Error ? error.message : t("detail.verifyFailed")
         );
      }
   };

   const handleDelete = (conceptIdToDelete: string, title: string) => {
      modal.confirm({
         title: t("detail.deleteTitle", { title }),
         content: t("detail.deleteContent"),
         okText: t("actions.delete"),
         okButtonProps: { danger: true },
         onOk: async () => {
            try {
               await deleteConcept.mutateAsync(conceptIdToDelete);
               message.success(t("detail.deletedSuccess"));
               navigate(getKnowledgePath(currentProject));
            } catch (error) {
               message.error(
                  error instanceof Error
                     ? error.message
                     : t("detail.deleteFailed")
               );
            }
         }
      });
   };

   if (!currentProject) {
      return null;
   }

   const trust = concept ? getTrustTierPresentation(concept) : null;
   const stale = concept ? isStale(concept) : false;
   const generatedAt = concept?.attestation?.generated?.at;
   const events = concept ? getVerificationEvents(concept) : [];
   const supersededTarget = concept?.superseded_by
      ? resolveConceptTarget(concept.superseded_by, concept.id || "")
      : null;
   const sources = concept?.attestation?.sources ?? [];

   return (
      <PageContainer
         title={concept ? getConceptTitle(concept) : t("detail.titleFallback")}
         description={t("detail.description")}
         routeName={RouteNames.PROJECT_KNOWLEDGE_DETAIL}
         project={currentProject}
         actions={
            concept ? (
               <Space>
                  <Button
                     type="primary"
                     icon={<CheckOutlined />}
                     loading={verifyConcept.isPending}
                     onClick={() => {
                        void handleVerify();
                     }}
                  >
                     {t("actions.verify")}
                  </Button>
                  <Button
                     icon={<EditOutlined />}
                     onClick={() => setEditorOpen(true)}
                  >
                     {t("actions.edit")}
                  </Button>
                  <Button
                     danger
                     icon={<DeleteOutlined />}
                     loading={deleteConcept.isPending}
                     onClick={() =>
                        handleDelete(concept.id || "", getConceptTitle(concept))
                     }
                  >
                     {t("actions.delete")}
                  </Button>
               </Space>
            ) : undefined
         }
      >
         {conceptQuery.isLoading ? (
            <LoadingSpinner />
         ) : conceptQuery.isError ? (
            <Alert
               type="error"
               showIcon
               title={t("detail.loadFailed")}
               description={
                  conceptQuery.error instanceof Error
                     ? conceptQuery.error.message
                     : undefined
               }
            />
         ) : !concept ? (
            <Card>
               <Empty description={t("detail.notFound")} />
            </Card>
         ) : (
            <Flex vertical gap="middle">
               <Space wrap>
                  <Tag>{concept.type}</Tag>
                  <ConceptStatusTag concept={concept} />
                  <ConceptTrustTag concept={concept} />
                  {(concept.tags ?? []).map((tag) => (
                     <Tag key={tag}>{tag}</Tag>
                  ))}
               </Space>

               {concept.description && (
                  <Typography.Paragraph style={{ marginBottom: 0 }}>
                     {concept.description}
                  </Typography.Paragraph>
               )}

               {stale && (
                  <Alert
                     type="warning"
                     showIcon
                     message={t("detail.staleTitle")}
                     description={
                        concept.attestation?.stale_after
                           ? t("detail.staleDescription", {
                                date:
                                   formatConceptDate(
                                      concept.attestation.stale_after
                                   ) || concept.attestation.stale_after
                             })
                           : t("detail.staleUnknownDate")
                     }
                  />
               )}

               {concept.status?.toLowerCase() === "deprecated" && (
                  <Alert
                     type="info"
                     showIcon
                     message={
                        supersededTarget ? (
                           <Space>
                              <span>{t("detail.deprecatedReplacedBy")}</span>
                              <Typography.Link
                                 onClick={() =>
                                    navigate(
                                       getKnowledgeDetailPath(
                                          currentProject,
                                          supersededTarget
                                       )
                                    )
                                 }
                              >
                                 {supersededTarget}
                              </Typography.Link>
                           </Space>
                        ) : (
                           t("detail.deprecatedRetired")
                        )
                     }
                  />
               )}

               <Card title={t("detail.body")}>
                  {concept.body ? (
                     <MarkdownRenderer content={bodyMarkdown} />
                  ) : (
                     <Typography.Text type="secondary">
                        {t("detail.noBody")}
                     </Typography.Text>
                  )}
               </Card>

               {sources.length > 0 && (
                  <Card title={t("detail.sources")}>
                     <Flex vertical gap={6}>
                        {sources.map((source, index) => {
                           const isUrl = /^https?:\/\//i.test(source.resource);
                           return (
                              <Flex
                                 key={
                                    source.id ?? `${source.resource}-${index}`
                                 }
                                 gap="small"
                                 wrap
                              >
                                 {source.id && <Tag>{source.id}</Tag>}
                                 {isUrl ? (
                                    <Typography.Link
                                       href={source.resource}
                                       target="_blank"
                                       rel="noreferrer"
                                    >
                                       {source.title || source.resource}
                                    </Typography.Link>
                                 ) : (
                                    <Typography.Text>
                                       {source.title || source.resource}
                                    </Typography.Text>
                                 )}
                                 {source.author && (
                                    <Typography.Text type="secondary">
                                       {t("detail.byAuthor", {
                                          author: formatActor(source.author)
                                       })}
                                    </Typography.Text>
                                 )}
                              </Flex>
                           );
                        })}
                     </Flex>
                  </Card>
               )}

               <Card title={t("detail.provenanceTitle")}>
                  <Descriptions column={1} size="small" bordered>
                     <Descriptions.Item label={t("detail.trustTier")}>
                        <Tag color={trust?.color}>{trust?.label}</Tag>
                     </Descriptions.Item>
                     <Descriptions.Item label={t("detail.generatedBy")}>
                        {getGeneratedBy(concept)
                           ? formatActor(getGeneratedBy(concept))
                           : "-"}
                     </Descriptions.Item>
                     <Descriptions.Item label={t("detail.lastContentChange")}>
                        {formatConceptDate(generatedAt) || "-"}
                     </Descriptions.Item>
                     <Descriptions.Item label={t("detail.verifiedLabel")}>
                        {events.length > 0 ? (
                           <Flex vertical gap={2}>
                              {events.map((event, index) => (
                                 <Space key={`${event.by}-${index}`} wrap>
                                    <span>{formatActor(event.by)}</span>
                                    <Typography.Text type="secondary">
                                       {formatConceptDate(event.at) ||
                                          t("detail.noDate")}
                                    </Typography.Text>
                                    {!isVerificationCurrent(concept, event) && (
                                       <Tag color="default">
                                          {t("detail.beforeLastChange")}
                                       </Tag>
                                    )}
                                 </Space>
                              ))}
                           </Flex>
                        ) : (
                           "-"
                        )}
                     </Descriptions.Item>
                     <Descriptions.Item label={t("detail.reviewBy")}>
                        {concept.attestation?.stale_after
                           ? formatConceptDate(
                                concept.attestation.stale_after
                             ) || concept.attestation.stale_after
                           : "-"}
                     </Descriptions.Item>
                     <Descriptions.Item label={t("detail.resource")}>
                        {concept.resource || "-"}
                     </Descriptions.Item>
                  </Descriptions>
               </Card>

               <Divider style={{ margin: 0 }} />
               <Typography.Text type="secondary">
                  {t("detail.conceptId")}{" "}
                  <Typography.Text code>{concept.id}</Typography.Text>
               </Typography.Text>
            </Flex>
         )}

         <ConceptEditorModal
            key={`${editorOpen ? "open" : "closed"}-${concept?.id ?? "new"}`}
            open={editorOpen}
            projectId={projectId}
            concept={concept ?? null}
            onClose={() => setEditorOpen(false)}
            onSaved={() => {
               void conceptQuery.refetch();
            }}
         />
      </PageContainer>
   );
};

export default KnowledgeDetailPage;
