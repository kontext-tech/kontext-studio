import PageContainer from "@/components/layout/SeoPageContainer";
import ConceptEditorModal from "@/features/knowledge/components/ConceptEditorModal";
import ConceptStatusTag from "@/features/knowledge/components/ConceptStatusTag";
import ConceptTrustTag from "@/features/knowledge/components/ConceptTrustTag";
import {
   useExportBundle,
   useImportBundle,
   useKnowledgeConcepts,
   useVerifyConcept
} from "@/features/knowledge/hooks/useKnowledge";
import {
   getConceptTemplates,
   type ConceptTemplate,
   formatConceptDate,
   getConceptFolder,
   getConceptTitle,
   getLatestCurrentVerification,
   isAgentVisible,
   isDraftConcept,
   isStale
} from "@/features/knowledge/utils/conceptPresentation";
import { useRoute } from "@/hooks/useRoute";
import { RouteNames } from "@/types";
import { useTranslation } from "@kontext-tech/i18n";
import {
   CheckOutlined,
   DownloadOutlined,
   PlusOutlined,
   ReloadOutlined,
   UploadOutlined
} from "@kontext-tech/icons";
import { useProject } from "@kontext-tech/project";
import type { OkfConceptView } from "@kontext-tech/schema";
import { DebouncedSearch, LoadingSpinner, useUiApp } from "@kontext-tech/ui";
import {
   Alert,
   Button,
   Card,
   Empty,
   Flex,
   Segmented,
   Space,
   Tag,
   Typography
} from "antd";
import { useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";

type KnowledgeFilter = "all" | "review" | "agent";

const conceptMatchesSearch = (
   concept: OkfConceptView,
   needle: string
): boolean =>
   !needle ||
   [
      getConceptTitle(concept),
      concept.id,
      concept.type,
      concept.description,
      concept.body,
      ...(concept.tags ?? [])
   ]
      .filter(Boolean)
      .some((value) => String(value).toLowerCase().includes(needle));

const KnowledgeListPage = () => {
   const { t } = useTranslation("knowledge");
   const { currentProject } = useProject();
   const projectId = currentProject?.id;
   const navigate = useNavigate();
   const { message, modal } = useUiApp();
   const { getKnowledgeDetailPath } = useRoute();
   const fileInputRef = useRef<HTMLInputElement>(null);
   const conceptTemplates = getConceptTemplates();

   const [searchText, setSearchText] = useState("");
   const [filter, setFilter] = useState<KnowledgeFilter>("all");
   const [editorOpen, setEditorOpen] = useState(false);
   const [editingConcept, setEditingConcept] = useState<OkfConceptView | null>(
      null
   );
   const [editorTemplate, setEditorTemplate] = useState<ConceptTemplate | null>(
      null
   );

   const conceptsQuery = useKnowledgeConcepts(projectId);
   const exportBundle = useExportBundle(projectId);
   const importBundle = useImportBundle(projectId);
   const verifyConcept = useVerifyConcept(projectId);

   const openConcept = (conceptId: string) => {
      if (!currentProject || !conceptId) {
         return;
      }
      navigate(getKnowledgeDetailPath(currentProject, conceptId));
   };

   const openCreate = (template: ConceptTemplate | null) => {
      setEditingConcept(null);
      setEditorTemplate(template);
      setEditorOpen(true);
   };

   const openEdit = (concept: OkfConceptView) => {
      setEditingConcept(concept);
      setEditorTemplate(null);
      setEditorOpen(true);
   };

   const handleVerify = async (concept: OkfConceptView) => {
      if (!concept.id) {
         return;
      }
      try {
         await verifyConcept.mutateAsync({ conceptId: concept.id });
         message.success(
            t("list.verifiedToast", { title: getConceptTitle(concept) })
         );
      } catch (error) {
         message.error(
            error instanceof Error ? error.message : t("list.verifyFailed")
         );
      }
   };

   const handleExport = async () => {
      try {
         await exportBundle.mutateAsync();
         message.success(t("list.exportSuccess"));
      } catch (error) {
         message.error(
            error instanceof Error ? error.message : t("list.exportFailed")
         );
      }
   };

   const handleImportFile = async (
      event: React.ChangeEvent<HTMLInputElement>
   ) => {
      const file = event.target.files?.[0];
      event.target.value = "";
      if (!file) {
         return;
      }
      let preview;
      try {
         preview = await importBundle.mutateAsync({ file, dryRun: true });
      } catch (error) {
         message.error(
            error instanceof Error ? error.message : t("list.importFailed")
         );
         return;
      }

      const warnings = preview.warnings ?? [];
      const newIds = preview.newConceptIds ?? [];
      const replacedIds = preview.replacedConceptIds ?? [];

      modal.confirm({
         title: t("import.title"),
         width: 560,
         okText:
            replacedIds.length > 0
               ? t("import.importAndReplace")
               : t("import.importOk"),
         content: (
            <Flex vertical gap="small">
               <Typography.Text>
                  {t("import.summary", {
                     count: preview.importedConceptCount,
                     newCount: newIds.length,
                     replacedCount: replacedIds.length
                  })}
               </Typography.Text>
               {replacedIds.length > 0 && (
                  <Alert
                     type="warning"
                     showIcon
                     message={t("import.existingOverwritten")}
                     description={
                        <Typography.Text>
                           {replacedIds.join(", ")}
                        </Typography.Text>
                     }
                  />
               )}
               {warnings.length > 0 && (
                  <Alert
                     type="info"
                     showIcon
                     message={t("import.notesFromBundle")}
                     description={
                        <ul style={{ paddingLeft: 18, margin: 0 }}>
                           {warnings.slice(0, 8).map((warning) => (
                              <li key={warning}>{warning}</li>
                           ))}
                           {warnings.length > 8 && (
                              <li>
                                 {t("import.moreWarnings", {
                                    count: warnings.length - 8
                                 })}
                              </li>
                           )}
                        </ul>
                     }
                  />
               )}
            </Flex>
         ),
         onOk: async () => {
            try {
               const result = await importBundle.mutateAsync({
                  file,
                  dryRun: false
               });
               const count = result.importedConceptCount;
               message.success(t("import.importedSuccess", { count }));
            } catch (error) {
               message.error(
                  error instanceof Error
                     ? error.message
                     : t("list.importFailed")
               );
            }
         }
      });
   };

   const concepts = useMemo(
      () => conceptsQuery.data ?? [],
      [conceptsQuery.data]
   );

   const reviewConcepts = useMemo(
      () =>
         concepts.filter(
            (concept) => isDraftConcept(concept) || isStale(concept)
         ),
      [concepts]
   );

   const agentVisibleCount = useMemo(
      () => concepts.filter(isAgentVisible).length,
      [concepts]
   );

   const searchNeedle = searchText.trim().toLowerCase();

   // Review items live only in the Needs review card; folder groups hold the
   // rest of the selected scope. One layout regardless of the active filter.
   const reviewMatches = useMemo(
      () =>
         reviewConcepts.filter((concept) =>
            conceptMatchesSearch(concept, searchNeedle)
         ),
      [reviewConcepts, searchNeedle]
   );

   const groupedConcepts = useMemo(() => {
      const reviewIds = new Set(reviewConcepts.map((concept) => concept.id));
      const source =
         filter === "review"
            ? []
            : filter === "agent"
              ? concepts.filter(isAgentVisible)
              : concepts.filter((concept) => !reviewIds.has(concept.id ?? ""));

      const groups = new Map<string, OkfConceptView[]>();
      for (const concept of source) {
         if (!conceptMatchesSearch(concept, searchNeedle)) {
            continue;
         }
         const folder = getConceptFolder(concept);
         const bucket = groups.get(folder) ?? [];
         bucket.push(concept);
         groups.set(folder, bucket);
      }
      return Array.from(groups.entries())
         .sort(([a], [b]) => a.localeCompare(b))
         .map(([folder, items]) => ({
            folder,
            items: [...items].sort((a, b) =>
               getConceptTitle(a).localeCompare(getConceptTitle(b))
            )
         }));
   }, [concepts, filter, reviewConcepts, searchNeedle]);

   if (!currentProject) {
      return null;
   }

   const renderConceptRow = (concept: OkfConceptView, showVerify = false) => {
      const latest = getLatestCurrentVerification(concept);
      return (
         <Flex
            key={concept.id || getConceptTitle(concept)}
            justify="space-between"
            align="center"
            gap="middle"
            style={{
               padding: "10px 0",
               borderBottom: "1px solid rgba(0, 0, 0, 0.06)"
            }}
         >
            <Flex vertical gap={2} style={{ minWidth: 0, flex: 1 }}>
               <Flex gap={6} align="center" wrap>
                  <Typography.Link
                     style={{ fontWeight: 500 }}
                     onClick={() => openConcept(concept.id || "")}
                  >
                     {getConceptTitle(concept)}
                  </Typography.Link>
                  <Tag>{concept.type}</Tag>
                  <ConceptStatusTag concept={concept} />
                  <ConceptTrustTag concept={concept} />
               </Flex>
               {concept.description && (
                  <Typography.Text type="secondary" ellipsis>
                     {concept.description}
                  </Typography.Text>
               )}
               <Flex gap={8} align="center" wrap>
                  <Typography.Text type="secondary" style={{ fontSize: 12 }}>
                     {concept.id}
                  </Typography.Text>
                  {(concept.tags ?? []).slice(0, 4).map((tag) => (
                     <Tag key={tag} style={{ marginInlineEnd: 0 }}>
                        {tag}
                     </Tag>
                  ))}
                  {latest?.at && (
                     <Typography.Text type="secondary" style={{ fontSize: 12 }}>
                        {t("list.verifiedAt", {
                           date: formatConceptDate(latest.at)
                        })}
                     </Typography.Text>
                  )}
               </Flex>
            </Flex>
            <Space>
               {showVerify && concept.id && (
                  <Button
                     size="small"
                     type="primary"
                     icon={<CheckOutlined />}
                     loading={verifyConcept.isPending}
                     onClick={() => {
                        void handleVerify(concept);
                     }}
                  >
                     {t("actions.verify")}
                  </Button>
               )}
               <Button
                  size="small"
                  onClick={() => openConcept(concept.id || "")}
               >
                  {t("actions.view")}
               </Button>
               <Button size="small" onClick={() => openEdit(concept)}>
                  {t("actions.edit")}
               </Button>
            </Space>
         </Flex>
      );
   };

   const hasConcepts = concepts.length > 0;

   const conceptsContent = conceptsQuery.isLoading ? (
      <LoadingSpinner />
   ) : conceptsQuery.isError ? (
      <Alert
         type="error"
         showIcon
         title={t("errors.loadConcepts")}
         description={
            conceptsQuery.error instanceof Error
               ? conceptsQuery.error.message
               : undefined
         }
      />
   ) : !hasConcepts ? (
      <Card>
         <Empty
            image={Empty.PRESENTED_IMAGE_SIMPLE}
            description={
               <Flex vertical gap={4}>
                  <Typography.Text strong>
                     {t("list.emptyTitle")}
                  </Typography.Text>
                  <Typography.Text type="secondary">
                     {t("list.emptyDescription")}
                  </Typography.Text>
               </Flex>
            }
         >
            <Space wrap>
               {conceptTemplates.map((template) => (
                  <Button
                     key={template.key}
                     onClick={() => openCreate(template)}
                  >
                     {template.label}
                  </Button>
               ))}
               <Button
                  type="primary"
                  icon={<PlusOutlined />}
                  onClick={() => openCreate(null)}
               >
                  {t("list.newConcept")}
               </Button>
            </Space>
         </Empty>
      </Card>
   ) : (
      <Flex vertical gap="middle">
         {filter !== "agent" && reviewMatches.length > 0 && (
            <Card
               size="small"
               styles={{ header: { background: "rgba(250, 173, 20, 0.12)" } }}
               title={
                  <Space>
                     <Typography.Text strong>
                        {t("list.needsReview")}
                     </Typography.Text>
                     <Tag color="gold">{reviewMatches.length}</Tag>
                     <Typography.Text
                        type="secondary"
                        style={{ fontWeight: 400 }}
                     >
                        {t("list.reviewHint")}
                     </Typography.Text>
                  </Space>
               }
            >
               {reviewMatches.map((concept) => renderConceptRow(concept, true))}
            </Card>
         )}

         {filter === "review" && reviewMatches.length === 0 ? (
            <Card>
               <Empty
                  image={Empty.PRESENTED_IMAGE_SIMPLE}
                  description={
                     searchNeedle
                        ? t("list.noReviewMatches")
                        : t("list.nothingNeedsReview")
                  }
               />
            </Card>
         ) : (
            groupedConcepts.map(({ folder, items }) => (
               <Card
                  key={folder}
                  size="small"
                  title={
                     <Space>
                        <Typography.Text
                           strong
                           style={{ textTransform: "capitalize" }}
                        >
                           {folder}
                        </Typography.Text>
                        <Typography.Text type="secondary">
                           {items.length}
                        </Typography.Text>
                     </Space>
                  }
               >
                  {items.map((concept) => renderConceptRow(concept))}
               </Card>
            ))
         )}

         {filter !== "review" &&
            reviewMatches.length === 0 &&
            groupedConcepts.length === 0 && (
               <Card>
                  <Empty
                     image={Empty.PRESENTED_IMAGE_SIMPLE}
                     description={t("list.noMatches")}
                  />
               </Card>
            )}
      </Flex>
   );

   return (
      <PageContainer
         key={`project-knowledge-${currentProject.id}`}
         title={t("list.title")}
         description={t("list.description", {
            project: currentProject.projectName || t("list.thisProject")
         })}
         routeName={RouteNames.PROJECT_KNOWLEDGE}
         project={currentProject}
         actions={
            <Space wrap>
               <Button
                  icon={<ReloadOutlined />}
                  loading={conceptsQuery.isFetching}
                  onClick={() => {
                     void conceptsQuery.refetch();
                  }}
               >
                  {t("list.refresh")}
               </Button>
               <Button
                  icon={<UploadOutlined />}
                  loading={importBundle.isPending}
                  onClick={() => fileInputRef.current?.click()}
               >
                  {t("list.import")}
               </Button>
               <Button
                  icon={<DownloadOutlined />}
                  loading={exportBundle.isPending}
                  onClick={() => {
                     void handleExport();
                  }}
               >
                  {t("list.export")}
               </Button>
               <Button
                  type="primary"
                  icon={<PlusOutlined />}
                  onClick={() => openCreate(null)}
               >
                  {t("list.newConcept")}
               </Button>
               <input
                  ref={fileInputRef}
                  type="file"
                  accept=".tar.gz,application/gzip"
                  style={{ display: "none" }}
                  onChange={(event) => {
                     void handleImportFile(event);
                  }}
               />
            </Space>
         }
         subContent={
            <Typography.Paragraph
               type="secondary"
               style={{ marginBottom: 0, maxWidth: 760 }}
            >
               {t("list.subContent")}
            </Typography.Paragraph>
         }
      >
         <Flex vertical gap="middle">
            <Flex wrap gap="middle" align="center" justify="space-between">
               <DebouncedSearch
                  placeholder={t("list.searchPlaceholder")}
                  allowClear
                  onSearch={setSearchText}
                  style={{ maxWidth: 360 }}
               />
               {hasConcepts && (
                  <Segmented<KnowledgeFilter>
                     value={filter}
                     onChange={setFilter}
                     options={[
                        {
                           label: t("list.filters.all", {
                              count: concepts.length
                           }),
                           value: "all"
                        },
                        {
                           label: t("list.filters.review", {
                              count: reviewConcepts.length
                           }),
                           value: "review"
                        },
                        {
                           label: t("list.filters.agent", {
                              count: agentVisibleCount
                           }),
                           value: "agent"
                        }
                     ]}
                  />
               )}
            </Flex>

            {conceptsContent}
         </Flex>

         <ConceptEditorModal
            key={`${editorOpen ? "open" : "closed"}-${editingConcept?.id ?? "new"}-${
               editorTemplate?.key ?? ""
            }`}
            open={editorOpen}
            projectId={projectId}
            concept={editingConcept}
            template={editorTemplate}
            onClose={() => setEditorOpen(false)}
         />
      </PageContainer>
   );
};

export default KnowledgeListPage;
