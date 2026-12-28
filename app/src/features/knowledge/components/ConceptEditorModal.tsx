import { useUpsertConcept } from "@/features/knowledge/hooks/useKnowledge";
import {
   DEPRECATED_STATUS,
   DRAFT_STATUS,
   STABLE_STATUS,
   COMMON_CONCEPT_TYPES,
   getConceptTypeLabel,
   type ConceptTemplate,
   suggestConceptId
} from "@/features/knowledge/utils/conceptPresentation";
import { MarkdownRenderer } from "@kontext-tech/chat";
import { useTranslation } from "@kontext-tech/i18n";
import type {
   OkfConcept,
   OkfConceptView,
   OkfSource
} from "@kontext-tech/schema";
import { useUiApp } from "@kontext-tech/ui";
import {
   AutoComplete,
   Button,
   Collapse,
   DatePicker,
   Divider,
   Flex,
   Form,
   Input,
   Modal,
   Radio,
   Select,
   Space,
   Typography
} from "antd";
import dayjs, { type Dayjs } from "dayjs";
import { useState } from "react";

interface ConceptFormValues {
   id: string;
   type: string;
   title?: string;
   description?: string;
   status?: string;
   tags?: string[];
   staleAfter?: Dayjs;
   resource?: string;
   sources?: OkfSource[];
   body?: string;
}

interface ConceptEditorModalProps {
   open: boolean;
   projectId?: string | null;
   concept?: OkfConceptView | null;
   /** Optional starter content when creating a new concept. */
   template?: ConceptTemplate | null;
   onClose: () => void;
   onSaved?: (concept: OkfConceptView) => void;
}

const toIsoString = (value?: Dayjs): string | undefined =>
   value ? value.toISOString() : undefined;

const toDayjs = (value?: string): Dayjs | undefined =>
   value ? dayjs(value) : undefined;

const toFormValues = (
   concept?: OkfConceptView | null,
   template?: ConceptTemplate | null
): Partial<ConceptFormValues> => {
   if (!concept) {
      return {
         id: "",
         type: template?.type ?? "Metric",
         description: template?.description,
         status: STABLE_STATUS,
         tags: [],
         body: template?.body ?? "",
         sources: []
      };
   }
   return {
      id: concept.id,
      type: concept.type,
      title: concept.title,
      description: concept.description,
      status: concept.status,
      tags: concept.tags,
      resource: concept.resource,
      sources: concept.attestation?.sources ?? [],
      staleAfter: toDayjs(concept.attestation?.stale_after),
      body: concept.body
   };
};

const toConcept = (
   values: ConceptFormValues,
   existing?: OkfConceptView | null
): OkfConcept => {
   const sources = (values.sources ?? [])
      .filter((source) => Boolean(source?.resource))
      .map((source) => ({
         ...source,
         title: source.title || undefined
      }));
   // Drop server-computed view fields; the stored concept keeps only its own
   // fields and any preserved frontmatter extensions.
   const existingBase = existing
      ? (({
           stale: _stale,
           agentVisible: _agentVisible,
           trustTier: _trustTier,
           ...rest
        }) => rest)(existing)
      : {};
   return {
      ...existingBase,
      id: values.id,
      type: values.type,
      title: values.title,
      description: values.description,
      resource: values.resource || undefined,
      status: values.status,
      tags: values.tags ?? [],
      body: values.body ?? "",
      metadata: existing?.metadata ?? {},
      // `generated` and `verified` are server-owned (stamp_human_edit); the
      // shape still carries defaulted fields the API type requires.
      attestation: {
         ...(existing?.attestation ?? {}),
         verified: existing?.attestation?.verified ?? [],
         sources,
         stale_after: toIsoString(values.staleAfter)
      }
   };
};

const ConceptEditorModal = ({
   open,
   projectId,
   concept,
   template,
   onClose,
   onSaved
}: ConceptEditorModalProps) => {
   const { t } = useTranslation("knowledge");
   const { message } = useUiApp();
   const statusOptions = [
      { label: t("editor.statusOptions.stable"), value: STABLE_STATUS },
      { label: t("editor.statusOptions.draft"), value: DRAFT_STATUS },
      { label: t("editor.statusOptions.deprecated"), value: DEPRECATED_STATUS }
   ];
   const [form] = Form.useForm<ConceptFormValues>();
   const upsertConcept = useUpsertConcept(projectId);
   const isEditing = Boolean(concept?.id);
   const [idTouched, setIdTouched] = useState(false);
   const [mode, setMode] = useState<"write" | "preview">("write");
   const [previewBody, setPreviewBody] = useState("");
   const [detailsOpen, setDetailsOpen] = useState<string[]>([]);
   const typeValue = Form.useWatch("type", form);

   const handleTitleChange = (title: string) => {
      if (!idTouched && !isEditing) {
         form.setFieldValue("id", suggestConceptId(title));
      }
   };

   const handleSubmit = async () => {
      let values: ConceptFormValues;
      try {
         values = await form.validateFields();
      } catch {
         // Surface errors that live inside the collapsed "More options"
         // panel (for example a missing Concept ID).
         setDetailsOpen(["details"]);
         return;
      }

      try {
         const saved = await upsertConcept.mutateAsync({
            conceptId: values.id,
            concept: toConcept(values, concept)
         });
         message.success(isEditing ? t("editor.updated") : t("editor.created"));
         onSaved?.(saved);
         onClose();
      } catch (error) {
         message.error(
            error instanceof Error ? error.message : t("editor.saveFailed")
         );
      }
   };

   return (
      <Modal
         title={isEditing ? t("editor.editTitle") : t("editor.newTitle")}
         open={open}
         onCancel={onClose}
         onOk={() => {
            void handleSubmit();
         }}
         confirmLoading={upsertConcept.isPending}
         okText={
            isEditing ? t("editor.saveChanges") : t("editor.createConcept")
         }
         width={760}
         destroyOnHidden
      >
         <Form
            form={form}
            layout="vertical"
            initialValues={toFormValues(concept, template)}
         >
            <Form.Item
               label={t("editor.titleLabel")}
               name="title"
               rules={[{ required: true, message: t("editor.titleRequired") }]}
            >
               <Input
                  placeholder={t("editor.titlePlaceholder")}
                  onChange={(event) => handleTitleChange(event.target.value)}
               />
            </Form.Item>

            <Space size="middle" style={{ display: "flex" }} align="start">
               <Form.Item
                  label={t("editor.typeLabel")}
                  name="type"
                  tooltip={t("editor.typeTooltip")}
                  style={{ width: 260 }}
                  rules={[
                     { required: true, message: t("editor.typeRequired") }
                  ]}
               >
                  <AutoComplete
                     options={COMMON_CONCEPT_TYPES.map((type) => ({
                        value: type,
                        label: getConceptTypeLabel(type)
                     }))}
                     placeholder={t("editor.typePlaceholder")}
                  />
               </Form.Item>
               <Form.Item
                  label={t("editor.statusLabel")}
                  name="status"
                  tooltip={t("editor.statusTooltip")}
                  style={{ flex: 1, minWidth: 260 }}
               >
                  <Select options={statusOptions} />
               </Form.Item>
            </Space>

            <Form.Item
               label={
                  <Flex justify="space-between" align="center" gap="small">
                     <span>{t("editor.bodyLabel")}</span>
                     <Radio.Group
                        size="small"
                        value={mode}
                        onChange={(event) => {
                           const nextMode = event.target.value as
                              "write" | "preview";
                           if (nextMode === "preview") {
                              setPreviewBody(
                                 (form.getFieldValue("body") as
                                    string | undefined) ?? ""
                              );
                           }
                           setMode(nextMode);
                        }}
                        options={[
                           { label: t("editor.write"), value: "write" },
                           { label: t("editor.preview"), value: "preview" }
                        ]}
                        optionType="button"
                     />
                  </Flex>
               }
               style={{ marginBottom: 8 }}
            >
               {mode === "write" ? (
                  <Form.Item
                     name="body"
                     noStyle
                     tooltip={t("editor.bodyTooltip")}
                  >
                     <Input.TextArea
                        rows={10}
                        placeholder={t("editor.bodyPlaceholder")}
                     />
                  </Form.Item>
               ) : (
                  <div
                     style={{
                        border: "1px solid rgba(0,0,0,0.12)",
                        borderRadius: 6,
                        padding: 12,
                        minHeight: 226
                     }}
                  >
                     {previewBody.trim() ? (
                        <MarkdownRenderer content={previewBody} />
                     ) : (
                        <Typography.Text type="secondary">
                           {t("editor.nothingToPreview")}
                        </Typography.Text>
                     )}
                  </div>
               )}
            </Form.Item>

            <Collapse
               size="small"
               activeKey={detailsOpen}
               onChange={(keys) =>
                  setDetailsOpen(Array.isArray(keys) ? keys : [keys])
               }
               items={[
                  {
                     key: "details",
                     forceRender: true,
                     label: t("editor.moreOptions"),
                     children: (
                        <>
                           <Form.Item
                              label={t("editor.conceptIdLabel")}
                              name="id"
                              tooltip={t("editor.conceptIdTooltip")}
                              rules={[
                                 {
                                    required: true,
                                    message: t("editor.conceptIdRequired")
                                 },
                                 {
                                    pattern:
                                       /^[A-Za-z0-9][A-Za-z0-9._-]*(\/[A-Za-z0-9][A-Za-z0-9._-]*)*$/,
                                    message: t("editor.conceptIdPattern")
                                 }
                              ]}
                           >
                              <Input
                                 placeholder={t("editor.conceptIdPlaceholder")}
                                 disabled={isEditing}
                                 onChange={() => setIdTouched(true)}
                              />
                           </Form.Item>

                           <Form.Item
                              label={t("editor.descriptionLabel")}
                              name="description"
                           >
                              <Input.TextArea
                                 rows={2}
                                 placeholder={t(
                                    "editor.descriptionPlaceholder"
                                 )}
                              />
                           </Form.Item>

                           <Form.Item label={t("editor.tagsLabel")} name="tags">
                              <Select
                                 mode="tags"
                                 tokenSeparators={[","]}
                                 placeholder={t("editor.tagsPlaceholder")}
                                 open={false}
                                 suffixIcon={null}
                              />
                           </Form.Item>

                           <Form.Item
                              label={t("editor.reviewByLabel")}
                              name="staleAfter"
                              tooltip={t("editor.reviewByTooltip")}
                           >
                              <DatePicker showTime style={{ width: "100%" }} />
                           </Form.Item>

                           <Form.Item
                              label={t("editor.resourceUrlLabel")}
                              name="resource"
                              tooltip={t("editor.resourceUrlTooltip")}
                           >
                              <Input
                                 placeholder={t(
                                    "editor.resourceUrlPlaceholder"
                                 )}
                              />
                           </Form.Item>

                           <Divider style={{ margin: "8px 0" }} />
                           <Typography.Text type="secondary">
                              {t("editor.sourcesNotePrefix")}{" "}
                              <code>{t("editor.sourcesNoteCode")}</code>
                              {t("editor.sourcesNoteSuffix")}
                           </Typography.Text>
                           <Form.List name="sources">
                              {(fields, { add, remove }) => (
                                 <Space
                                    direction="vertical"
                                    style={{ width: "100%", marginTop: 8 }}
                                 >
                                    {fields.map((field) => (
                                       <Flex
                                          key={field.key}
                                          gap="small"
                                          align="start"
                                       >
                                          <Form.Item
                                             name={[field.name, "id"]}
                                             style={{
                                                width: 130,
                                                marginBottom: 0
                                             }}
                                          >
                                             <Input
                                                placeholder={t(
                                                   "editor.sourceIdPlaceholder"
                                                )}
                                             />
                                          </Form.Item>
                                          <Form.Item
                                             name={[field.name, "resource"]}
                                             style={{
                                                flex: 1,
                                                marginBottom: 0
                                             }}
                                             rules={[
                                                {
                                                   required: true,
                                                   message: t(
                                                      "editor.sourceUrlRequired"
                                                   )
                                                }
                                             ]}
                                          >
                                             <Input placeholder="https://..." />
                                          </Form.Item>
                                          <Form.Item
                                             name={[field.name, "title"]}
                                             style={{
                                                flex: 1,
                                                marginBottom: 0
                                             }}
                                          >
                                             <Input
                                                placeholder={t(
                                                   "editor.sourceTitlePlaceholder"
                                                )}
                                             />
                                          </Form.Item>
                                          <Button
                                             onClick={() => remove(field.name)}
                                          >
                                             {t("editor.remove")}
                                          </Button>
                                       </Flex>
                                    ))}
                                    <Button
                                       type="dashed"
                                       onClick={() => add({ resource: "" })}
                                       block
                                    >
                                       {t("editor.addSource")}
                                    </Button>
                                 </Space>
                              )}
                           </Form.List>
                        </>
                     )
                  }
               ]}
            />

            <Typography.Paragraph
               type="secondary"
               style={{ marginTop: 12, marginBottom: 0 }}
            >
               {typeValue ? t("editor.typeSummary", { type: typeValue }) : ""}
               {t("editor.verificationNoteBefore")}{" "}
               <strong>{t("editor.verificationNoteStrong")}</strong>{" "}
               {t("editor.verificationNoteAfter")}
            </Typography.Paragraph>
         </Form>
      </Modal>
   );
};

export default ConceptEditorModal;
