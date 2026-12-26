import { z } from "zod";

const IsoDateTimeStringSchema = z.string().datetime({ offset: true });

export const OkfProvenanceActorSchema = z.object({
   by: z.string(),
   // OKF §5.2 marks only `by` as REQUIRED. The timestamp is recommended but a
   // consumer MUST NOT reject a concept for a missing optional trust field.
   at: IsoDateTimeStringSchema.optional()
});

export const OkfSourceSchema = z.object({
   // OKF §5.1: `id` is optional (a stable key used only for per-claim footnotes).
   id: z.string().optional(),
   resource: z.string(),
   title: z.string().optional(),
   author: z.string().optional(),
   last_modified: IsoDateTimeStringSchema.optional(),
   usage_count: z.number().int().optional(),
   // OKF §5.1: a single entry MAY carry its own `usage_window` to override the
   // shared top-level one.
   usage_window: z.record(z.string(), z.unknown()).optional()
});

export const OkfAttestationSchema = z.object({
   generated: OkfProvenanceActorSchema.optional(),
   // OKF v0.3 §5.2 defines `verified` as a list of verification events; each
   // event requires `by` and `at`, but consumers ignore malformed events rather
   // than rejecting the concept, so both stay lenient here.
   verified: z.array(OkfProvenanceActorSchema).default([]),
   stale_after: IsoDateTimeStringSchema.optional(),
   sources: z.array(OkfSourceSchema).default([])
});

export const OkfConceptSchema = z
   .object({
      type: z.string(),
      title: z.string().optional(),
      description: z.string().optional(),
      //: Canonical URI of the underlying asset (OKF v0.2 `resource`).
      resource: z.string().optional(),
      tags: z.array(z.string()).default([]),
      status: z.string().optional(),
      //: OKF v0.1 `timestamp` — kept for reading older bundles only; producers
      //: do not write it (v0.2+ uses `generated.at` / `verified[].at`).
      timestamp: IsoDateTimeStringSchema.optional(),
      //: OKF v0.3 §5.4 `superseded_by` — path to the concept that replaces a
      //: deprecated concept. Meaningful only with ``status: deprecated``.
      superseded_by: z.string().optional(),
      body: z.string().default(""),
      attestation: OkfAttestationSchema.optional(),
      //: Optional stable identity. OKF itself keys concepts by file path; when
      //: absent, the storage layer derives the id from the file path.
      id: z.string().optional(),
      metadata: z.record(z.string(), z.unknown()).default({})
   })
   // OKF §4.1: consumers MUST preserve unknown keys and MUST NOT reject
   // documents with unrecognized frontmatter fields.
   .catchall(z.unknown());

/**
 * Trust tier derived from a concept's current verification events.
 *
 * Kontext only writes human verifications, so the tier answers one question:
 * has a person confirmed the current content?
 */
export const OkfTrustTierSchema = z.enum(["unverified", "human-reviewed"]);

/** Concept as served by the API, with server-computed lifecycle state. */
export const OkfConceptViewSchema = OkfConceptSchema.extend({
   stale: z
      .boolean()
      .describe("Whether the review date has passed or could not be read"),
   agentVisible: z
      .boolean()
      .describe("Whether agents can retrieve the concept right now"),
   trustTier: OkfTrustTierSchema.describe(
      "Human-review state derived from current verification events"
   )
});

export type OkfProvenanceActor = z.infer<typeof OkfProvenanceActorSchema>;
export type OkfSource = z.infer<typeof OkfSourceSchema>;
export type OkfAttestation = z.infer<typeof OkfAttestationSchema>;
export type OkfConcept = z.infer<typeof OkfConceptSchema>;
export type OkfTrustTier = z.infer<typeof OkfTrustTierSchema>;
export type OkfConceptView = z.infer<typeof OkfConceptViewSchema>;
