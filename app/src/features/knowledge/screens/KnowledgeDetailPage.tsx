import PageContainer from "@/components/layout/SeoPageContainer";
import ConceptEditorModal from "@/features/knowledge/components/ConceptEditorModal";
import ConceptStatusTag from "@/features/knowledge/components/ConceptStatusTag";
import ConceptTrustTag from "@/features/knowledge/components/ConceptTrustTag";
import {
   useDeleteConcept,
   useKnowledgeConcept,
   useKnowledgeConcepts,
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
   const params = useParams<{ "*": string }>();
   const conceptId = params["*"];
   const { currentProject } = useProject();
   const projectId = currentProject?.id;
   const navigate = useNavigate();
   const { message, modal } = useUiApp();
   const { getKnowledgePath, getKnowledgeDetailPath } = useRoute();

   const [editorOpen, setEditorOpen] = useState(false);
   const conceptQuery = useKnowledgeConcept(projectId, conceptId);
   const conceptsQuery = useKnowledgeConcepts(projectId);
   const deleteConcept = useDeleteConcept(projectId);
   const verifyConcept = useVerifyConcept(projectId);

   const concept = conceptQuery.data;

   const bodyMarkdown = useMemo(() => {
      if (!concept?.body) {
         return "";
      }
      const concepts = conceptsQuery.data ?? [];
      const existingIds = new Set(concepts.map((item) => item.id || ""));
      return resolveConceptLinks(concept.body, concept.id || "", (targetId) => {
         if (!existingIds.has(targetId) || !currentProject) {
            return null;
         }
         return getKnowledgeDetailPath(currentProject, targetId);
      });
   }, [concept, conceptsQuery.data, currentProject, getKnowledgeDetailPath]);

   const handleVerify = async () => {
      if (!concept?.id) {
         return;
      }
      try {
         await verifyConcept.mutateAsync({ conceptId: concept.id });
         message.success("Verified — now human-reviewed");
      } catch (error) {
         message.error(
            error instanceof Error ? error.message : "Failed to verify concept"
         );
      }
   };

   const handleDelete = (conceptIdToDelete: string, title: string) => {
      modal.confirm({
         title: `Delete "${title}"?`,
         content:
            "This removes the concept from the durable OKF store and its knowledge-index projection.",
         okText: "Delete",
         okButtonProps: { danger: true },
         onOk: async () => {
            try {
               await deleteConcept.mutateAsync(conceptIdToDelete);
               message.success("Concept deleted");
               navigate(getKnowledgePath(currentProject));
            } catch (error) {
               message.error(
                  error instanceof Error
                     ? error.message
                     : "Failed to delete concept"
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
   const supersededExists =
      supersededTarget !== null &&
      (conceptsQuery.data ?? []).some((item) => item.id === supersededTarget);
   const sources = concept?.attestation?.sources ?? [];

   return (
      <PageContainer
         title={concept ? getConceptTitle(concept) : "Knowledge Concept"}
         description="Curated knowledge concept."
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
                     Verify
                  </Button>
                  <Button
                     icon={<EditOutlined />}
                     onClick={() => setEditorOpen(true)}
                  >
                     Edit
                  </Button>
                  <Button
                     danger
                     icon={<DeleteOutlined />}
                     loading={deleteConcept.isPending}
                     onClick={() =>
                        handleDelete(concept.id || "", getConceptTitle(concept))
                     }
                  >
                     Delete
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
               title="Failed to load concept"
               description={
                  conceptQuery.error instanceof Error
                     ? conceptQuery.error.message
                     : undefined
               }
            />
         ) : !concept ? (
            <Card>
               <Empty description="This concept could not be found." />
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
                     message="This concept is stale"
                     description={
                        concept.attestation?.stale_after
                           ? `Its review date was ${
                                formatConceptDate(
                                   concept.attestation.stale_after
                                ) || concept.attestation.stale_after
                             }. Agents stop using it until it is verified again — click Verify after checking it against its sources.`
                           : "Its review date could not be read. Verify it to refresh the review date."
                     }
                  />
               )}

               {concept.status?.toLowerCase() === "deprecated" && (
                  <Alert
                     type="info"
                     showIcon
                     message={
                        supersededTarget && supersededExists ? (
                           <Space>
                              <span>Deprecated — replaced by</span>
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
                        ) : supersededTarget ? (
                           `Deprecated — replaced by ${supersededTarget} (not written yet)`
                        ) : (
                           "Deprecated — retired and no longer served to agents."
                        )
                     }
                  />
               )}

               <Card title="Body">
                  {concept.body ? (
                     <MarkdownRenderer content={bodyMarkdown} />
                  ) : (
                     <Typography.Text type="secondary">
                        No body content.
                     </Typography.Text>
                  )}
               </Card>

               {sources.length > 0 && (
                  <Card title="Sources">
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
                                       by {formatActor(source.author)}
                                    </Typography.Text>
                                 )}
                              </Flex>
                           );
                        })}
                     </Flex>
                  </Card>
               )}

               <Card title="Provenance & trust">
                  <Descriptions column={1} size="small" bordered>
                     <Descriptions.Item label="Trust tier">
                        <Tag color={trust?.color}>{trust?.label}</Tag>
                     </Descriptions.Item>
                     <Descriptions.Item label="Generated by">
                        {getGeneratedBy(concept)
                           ? formatActor(getGeneratedBy(concept))
                           : "-"}
                     </Descriptions.Item>
                     <Descriptions.Item label="Last content change">
                        {formatConceptDate(generatedAt) || "-"}
                     </Descriptions.Item>
                     <Descriptions.Item label="Verified">
                        {events.length > 0 ? (
                           <Flex vertical gap={2}>
                              {events.map((event, index) => (
                                 <Space key={`${event.by}-${index}`} wrap>
                                    <span>{formatActor(event.by)}</span>
                                    <Typography.Text type="secondary">
                                       {formatConceptDate(event.at) ||
                                          "no date"}
                                    </Typography.Text>
                                    {!isVerificationCurrent(concept, event) && (
                                       <Tag color="default">
                                          before last change
                                       </Tag>
                                    )}
                                 </Space>
                              ))}
                           </Flex>
                        ) : (
                           "-"
                        )}
                     </Descriptions.Item>
                     <Descriptions.Item label="Review by">
                        {concept.attestation?.stale_after
                           ? formatConceptDate(
                                concept.attestation.stale_after
                             ) || concept.attestation.stale_after
                           : "-"}
                     </Descriptions.Item>
                     <Descriptions.Item label="Resource">
                        {concept.resource || "-"}
                     </Descriptions.Item>
                  </Descriptions>
               </Card>

               <Divider style={{ margin: 0 }} />
               <Typography.Text type="secondary">
                  Concept ID:{" "}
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
