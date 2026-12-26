import { useUpsertConcept } from "@/features/knowledge/hooks/useKnowledge";
import {
   DEPRECATED_STATUS,
   DRAFT_STATUS,
   STABLE_STATUS,
   COMMON_CONCEPT_TYPES,
   type ConceptTemplate,
   suggestConceptId
} from "@/features/knowledge/utils/conceptPresentation";
import { MarkdownRenderer } from "@kontext-tech/chat";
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

// OKF v0.3 lifecycle vocabulary (open vocabulary; these are the recommended ones).
const STATUS_OPTIONS = [
   { label: "Stable — ready for agents", value: STABLE_STATUS },
   { label: "Draft — awaiting review", value: DRAFT_STATUS },
   { label: "Deprecated — retired", value: DEPRECATED_STATUS }
];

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
   const { message } = useUiApp();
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
         message.success(isEditing ? "Concept updated" : "Concept created");
         onSaved?.(saved);
         onClose();
      } catch (error) {
         message.error(
            error instanceof Error ? error.message : "Failed to save concept"
         );
      }
   };

   return (
      <Modal
         title={isEditing ? "Edit Concept" : "New Concept"}
         open={open}
         onCancel={onClose}
         onOk={() => {
            void handleSubmit();
         }}
         confirmLoading={upsertConcept.isPending}
         okText={isEditing ? "Save Changes" : "Create Concept"}
         width={760}
         destroyOnHidden
      >
         <Form
            form={form}
            layout="vertical"
            initialValues={toFormValues(concept, template)}
         >
            <Form.Item
               label="Title"
               name="title"
               rules={[{ required: true, message: "Enter a title" }]}
            >
               <Input
                  placeholder="e.g. Net Revenue (fiscal year)"
                  onChange={(event) => handleTitleChange(event.target.value)}
               />
            </Form.Item>

            <Space size="middle" style={{ display: "flex" }} align="start">
               <Form.Item
                  label="Type"
                  name="type"
                  tooltip="OKF `type` is the only required field. Pick a common one or type your own."
                  style={{ width: 260 }}
                  rules={[{ required: true, message: "Enter a type" }]}
               >
                  <AutoComplete
                     options={COMMON_CONCEPT_TYPES.map((type) => ({
                        value: type
                     }))}
                     placeholder="Metric, Entity, Join, Golden Query, ..."
                  />
               </Form.Item>
               <Form.Item
                  label="Status"
                  name="status"
                  tooltip="Stable concepts are served to agents. Drafts stay visible here for review; deprecated concepts are kept for history."
                  style={{ flex: 1, minWidth: 260 }}
               >
                  <Select options={STATUS_OPTIONS} />
               </Form.Item>
            </Space>

            <Form.Item
               label={
                  <Flex justify="space-between" align="center" gap="small">
                     <span>Body</span>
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
                           { label: "Write", value: "write" },
                           { label: "Preview", value: "preview" }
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
                     tooltip="Markdown. Prefer the conventional headings: # Definition, # Schema, # Examples, # Computation."
                  >
                     <Input.TextArea
                        rows={10}
                        placeholder="Write the definition, formula, or rule. Use [Title](/metrics/other.md) to link related concepts."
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
                           Nothing to preview yet.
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
                     label: "More options (id, description, tags, review date, sources, resource URL)",
                     children: (
                        <>
                           <Form.Item
                              label="Concept ID"
                              name="id"
                              tooltip="Stable identity (the file path in the bundle), e.g. metrics/total-revenue. Agents and links use it."
                              rules={[
                                 {
                                    required: true,
                                    message: "Enter a concept id"
                                 },
                                 {
                                    pattern:
                                       /^[A-Za-z0-9][A-Za-z0-9._-]*(\/[A-Za-z0-9][A-Za-z0-9._-]*)*$/,
                                    message:
                                       "Use lowercase path segments like metrics/total-revenue (letters, digits, '.', '_', '-')"
                                 }
                              ]}
                           >
                              <Input
                                 placeholder="metrics/total-revenue"
                                 disabled={isEditing}
                                 onChange={() => setIdTouched(true)}
                              />
                           </Form.Item>

                           <Form.Item label="Description" name="description">
                              <Input.TextArea
                                 rows={2}
                                 placeholder="One sentence summary shown in lists and search snippets."
                              />
                           </Form.Item>

                           <Form.Item label="Tags" name="tags">
                              <Select
                                 mode="tags"
                                 tokenSeparators={[","]}
                                 placeholder="Add tags"
                                 open={false}
                                 suffixIcon={null}
                              />
                           </Form.Item>

                           <Form.Item
                              label="Review by (stale after)"
                              name="staleAfter"
                              tooltip="After this date the concept is marked stale and agents stop using it until someone verifies it again. Leave empty if no review date is known."
                           >
                              <DatePicker showTime style={{ width: "100%" }} />
                           </Form.Item>

                           <Form.Item
                              label="Resource URL"
                              name="resource"
                              tooltip="Canonical reference to the asset this concept is about. Link a catalog table as kontext://catalog/<connection>/<namespace>/<table> so retrieval combines your note with live schema; use a URL for external material. Skip for abstract concepts."
                           >
                              <Input placeholder="kontext://catalog/<connection>/<namespace>/<table>" />
                           </Form.Item>

                           <Divider style={{ margin: "8px 0" }} />
                           <Typography.Text type="secondary">
                              Sources — where the content comes from. Use the
                              source id in a footnote like{" "}
                              <code>[^handbook]</code> to cite a specific claim.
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
                                             <Input placeholder="id (optional)" />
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
                                                   message: "Source URL or path"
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
                                             <Input placeholder="Title (optional)" />
                                          </Form.Item>
                                          <Button
                                             onClick={() => remove(field.name)}
                                          >
                                             Remove
                                          </Button>
                                       </Flex>
                                    ))}
                                    <Button
                                       type="dashed"
                                       onClick={() => add({ resource: "" })}
                                       block
                                    >
                                       Add source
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
               {typeValue ? `Type: ${typeValue}. ` : ""}
               Verification is recorded separately: save the concept, then use{" "}
               <strong>Verify</strong> on its page to mark it human-reviewed.
            </Typography.Paragraph>
         </Form>
      </Modal>
   );
};

export default ConceptEditorModal;
