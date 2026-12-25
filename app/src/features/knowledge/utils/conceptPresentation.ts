import type { OkfConcept } from "@kontext-tech/schema";

// OKF v0.3 lifecycle vocabulary (open vocabulary; these are the recommended
// values). Kontext historically wrote "proposed" and "active"; both are still
// recognized when reading older bundles.
export const DRAFT_STATUS = "draft";
export const STABLE_STATUS = "stable";
export const DEPRECATED_STATUS = "deprecated";

const STABLE_ALIASES = new Set([STABLE_STATUS, "active"]);
const DRAFT_ALIASES = new Set([DRAFT_STATUS, "proposed", "pending"]);
const RETIRED_ALIASES = new Set([DEPRECATED_STATUS, "retired", "archived"]);

type StatusKind = "current" | "draft" | "retired" | "unknown" | "absent";

/**
 * Single place mapping an OKF status value to its lifecycle kind. Mirrors the
 * Python `status_kind` helper in kontext.okf.trust (OKF §5.4: absent means
 * stable; an unknown value is not stable).
 */
const statusKind = (status?: string | null): StatusKind => {
   const normalized = (status || "").trim().toLowerCase();
   if (!normalized) {
      return "absent";
   }
   if (STABLE_ALIASES.has(normalized)) {
      return "current";
   }
   if (DRAFT_ALIASES.has(normalized)) {
      return "draft";
   }
   if (RETIRED_ALIASES.has(normalized)) {
      return "retired";
   }
   return "unknown";
};

/** Trust tiers, lowest to highest (OKF v0.3 §5.3). */
export type TrustTier = "unverified" | "machine-confirmed" | "human-reviewed";

export const TRUST_UNVERIFIED: TrustTier = "unverified";
export const TRUST_MACHINE_CONFIRMED: TrustTier = "machine-confirmed";
export const TRUST_HUMAN_REVIEWED: TrustTier = "human-reviewed";

/** Common concept types offered by the editor; OKF accepts any custom type. */
export const COMMON_CONCEPT_TYPES = [
   "Metric",
   "Entity",
   "Join",
   "Golden Query",
   "Table",
   "Reference"
];

export interface ConceptTemplate {
   key: string;
   label: string;
   type: string;
   description: string;
   body: string;
}

/** Starter bodies for the most useful data-analysis concepts. */
export const CONCEPT_TEMPLATES: ConceptTemplate[] = [
   {
      key: "metric",
      label: "Metric",
      type: "Metric",
      description: "What a business measure means and how it should be used.",
      body: `# Definition
Describe what this metric measures and why it matters.

# Business rules
Filters, exclusions (e.g. test accounts), grain, and common pitfalls.

# Notes
Caveats and who approved the definition. Keep executable SQL in a Golden Query concept so the definition stays readable.

# Related
Link related concepts with markdown links, e.g. [Invoices](/entities/invoices.md).
`
   },
   {
      key: "entity",
      label: "Entity",
      type: "Entity",
      description:
         "The business meaning and grain of a catalog table or dataset.",
      body: `# Grain
What one row represents (e.g. one invoice line after cancellations are excluded).

# Business meaning
What the business calls this dataset and what questions it answers.

# Business rules
Exclusions, key definitions, and semantics that the catalog schema cannot express.
The catalog owns the columns, so do not copy the column list here. Set Resource URL in More options to
kontext://catalog/<connection>/<namespace>/<table> so agents combine this note with live schema.

# Related
Link related concepts with markdown links, e.g. [Revenue](/metrics/revenue.md).
`
   },
   {
      key: "join",
      label: "Join",
      type: "Join",
      description:
         "An approved relationship between datasets and why it is safe.",
      body: `# Relationship
Describe which datasets are joined and on which keys; link both concepts with markdown links.

# Cardinality and caveats
Why this join is safe (one-to-many, deduplication, filters, exclusions) and when not to use it.

# Verification
What was checked and against which sources.
`
   },
   {
      key: "query",
      label: "Golden query",
      type: "Golden Query",
      description: "A reviewed query the agent can reuse instead of guessing.",
      body: `# Question
The business question this query answers.

# Computation
\`\`\`sql
-- Reviewed, runnable SQL.
SELECT ...
\`\`\`

# Notes
Parameters and when to use this query.
`
   }
];

export const getConceptTitle = (concept: OkfConcept): string =>
   concept.title || concept.id || "Untitled concept";

/** Turn a title into a safe bundle path segment (matches the server rules). */
export const slugifyTitle = (title: string): string => {
   const slug = title
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "");
   return slug || "untitled";
};

/** Default concept id for a new concept in a folder. */
export const suggestConceptId = (title: string, folder = "concepts"): string =>
   `${folder}/${slugifyTitle(title)}`;

/** Folder (first id segment) grouping concepts in the list. */
export const getConceptFolder = (concept: OkfConcept): string => {
   const id = concept.id || "";
   const slash = id.indexOf("/");
   return slash > 0 ? id.slice(0, slash) : "general";
};

/** Parse an OKF timestamp (date-only means midnight UTC per OKF v0.3 §5). */
export const parseOkfDate = (value?: string | null): number | null => {
   if (!value) {
      return null;
   }
   const trimmed = value.trim();
   if (/^\d{4}-\d{2}-\d{2}$/.test(trimmed)) {
      return Date.parse(`${trimmed}T00:00:00Z`);
   }
   const parsed = Date.parse(trimmed);
   return Number.isFinite(parsed) ? parsed : null;
};

/**
 * A concept is stale when `stale_after` is reached (now >= stale_after) or the
 * value is malformed (OKF v0.3 §5.5; malformed is never fresh).
 */
export const isStale = (concept: OkfConcept): boolean => {
   const staleAfter = concept.attestation?.stale_after;
   if (!staleAfter) {
      return false;
   }
   const parsed = parseOkfDate(staleAfter);
   if (parsed === null) {
      return true;
   }
   return parsed <= Date.now();
};

/**
 * Whether an agent would be served this concept right now: current lifecycle
 * and fresh. Mirrors the server's OKF v0.3 rules (unknown status is not
 * stable and is excluded; malformed stale_after is not fresh).
 */
export const isAgentVisible = (concept: OkfConcept): boolean => {
   const kind = statusKind(concept.status);
   return (kind === "absent" || kind === "current") && !isStale(concept);
};

export const isDraftConcept = (concept: OkfConcept): boolean =>
   statusKind(concept.status) === "draft";

export interface ConceptStatusPresentation {
   label: string;
   color: string;
}

export const getConceptStatus = (
   concept: OkfConcept
): ConceptStatusPresentation => {
   const raw = (concept.status || "").trim().toLowerCase();
   switch (statusKind(concept.status)) {
      case "draft":
         return { label: "draft", color: "gold" };
      case "retired":
         return { label: raw, color: "red" };
      case "unknown":
         return { label: raw, color: "orange" };
      default:
         return { label: "stable", color: "green" };
   }
};

export interface VerificationEvent {
   by: string;
   at?: string;
}

export const getVerificationEvents = (
   concept: OkfConcept
): VerificationEvent[] =>
   (concept.attestation?.verified ?? []).filter((event) => Boolean(event.by));

const latestOf = (
   events: VerificationEvent[]
): VerificationEvent | undefined => {
   const dated = events.filter((event) => event.at);
   if (dated.length === 0) {
      return undefined;
   }
   return dated.reduce((latest, event) =>
      (parseOkfDate(event.at) ?? 0) > (parseOkfDate(latest.at) ?? 0)
         ? event
         : latest
   );
};

/** Latest verification that still counts (after the last content change). */
export const getLatestCurrentVerification = (
   concept: OkfConcept
): VerificationEvent | undefined =>
   latestOf(
      getVerificationEvents(concept).filter((event) =>
         isVerificationCurrent(concept, event)
      )
   );

export const getGeneratedBy = (concept: OkfConcept): string | undefined =>
   concept.attestation?.generated?.by;

/** Whether a verification event happened before the last content change. */
export const isVerificationCurrent = (
   concept: OkfConcept,
   event: VerificationEvent
): boolean => {
   const generatedAt = parseOkfDate(concept.attestation?.generated?.at);
   const verifiedAt = parseOkfDate(event.at);
   if (verifiedAt === null) {
      return false;
   }
   return generatedAt === null || verifiedAt >= generatedAt;
};

/**
 * Compute the OKF v0.3 trust tier (§5.3) from current verification events.
 * Only a current `human:` actor earns human-reviewed.
 */
export const getTrustTier = (concept: OkfConcept): TrustTier => {
   const current = getVerificationEvents(concept).filter((event) =>
      isVerificationCurrent(concept, event)
   );
   if (
      current.some((event) =>
         event.by.trim().toLowerCase().startsWith("human:")
      )
   ) {
      return TRUST_HUMAN_REVIEWED;
   }
   if (current.length > 0) {
      return TRUST_MACHINE_CONFIRMED;
   }
   return TRUST_UNVERIFIED;
};

export const getTrustTierPresentation = (
   concept: OkfConcept
): { tier: TrustTier; label: string; color: string } => {
   const tier = getTrustTier(concept);
   switch (tier) {
      case TRUST_HUMAN_REVIEWED:
         return { tier, label: "Human-reviewed", color: "green" };
      case TRUST_MACHINE_CONFIRMED:
         return { tier, label: "Machine-confirmed", color: "blue" };
      default:
         return { tier, label: "Unverified", color: "default" };
   }
};

const UUID_PATTERN =
   /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

const ACTOR_SCHEME_LABELS: Record<string, string> = {
   human: "User",
   team: "Team",
   process: "Process"
};

/**
 * Strip the actor scheme for display (``human:alice`` -> ``alice``). UUID
 * actors (Kontext maps its auth ids to ``human:<uuid>``) are shortened to a
 * readable label instead of showing the raw identifier.
 */
export const formatActor = (actor?: string): string => {
   if (!actor) {
      return "";
   }
   const colon = actor.indexOf(":");
   const slash = actor.indexOf("/");
   if (colon > 0 && (slash === -1 || colon < slash)) {
      const scheme = actor.slice(0, colon).toLowerCase();
      const id = actor.slice(colon + 1);
      const label = ACTOR_SCHEME_LABELS[scheme] ?? scheme;
      if (UUID_PATTERN.test(id)) {
         return `${label} ${id.slice(0, 8)}`;
      }
      return id;
   }
   return actor;
};

export const formatConceptDate = (value?: string): string => {
   if (!value) {
      return "";
   }
   const parsed = parseOkfDate(value);
   return parsed !== null ? new Date(parsed).toLocaleString() : value;
};

/**
 * Resolve an OKF link/path target to a bundle concept id.
 *
 * OKF v0.3 §6: a target with a URI scheme is external; one starting with `/`
 * resolves from the bundle root; anything else resolves from the directory of
 * the current concept. Returns null for external or out-of-bundle targets.
 */
export const resolveConceptTarget = (
   target: string,
   conceptId: string
): string | null => {
   const trimmed = target.trim();
   if (
      !trimmed ||
      /^[a-z][a-z0-9+.-]*:/i.test(trimmed) ||
      trimmed.startsWith("//")
   ) {
      return null;
   }
   const withoutFragment = trimmed.split("#")[0];
   if (!withoutFragment) {
      return null;
   }
   let decoded = withoutFragment;
   try {
      decoded = decodeURIComponent(withoutFragment);
   } catch {
      // Keep the raw value when it is not valid percent-encoding.
   }
   const stripMd = (value: string) =>
      value.endsWith(".md") ? value.slice(0, -3) : value;

   if (decoded.startsWith("/")) {
      return stripMd(decoded.slice(1));
   }
   const baseSegments = conceptId.split("/").slice(0, -1);
   const segments = [...baseSegments];
   for (const part of decoded.split("/")) {
      if (part === "" || part === ".") {
         continue;
      }
      if (part === "..") {
         if (segments.length === 0) {
            return null;
         }
         segments.pop();
      } else {
         segments.push(part);
      }
   }
   return stripMd(segments.join("/"));
};

const MARKDOWN_LINK_PATTERN =
   /\[([^\]]*)\]\(\s*([^)\s]+)((?:\s+"[^"]*")?\s*)\)/g;

/**
 * Rewrite markdown links that resolve to concepts in the project so they point
 * at the in-app concept page. Unresolved targets are left untouched (broken
 * links are valid OKF — the concept may not be written yet).
 */
export const resolveConceptLinks = (
   markdown: string,
   conceptId: string,
   routeForConcept: (targetId: string) => string | null
): string =>
   markdown.replace(
      MARKDOWN_LINK_PATTERN,
      (match, text: string, target: string, tail: string) => {
         const resolved = resolveConceptTarget(target, conceptId);
         if (!resolved) {
            return match;
         }
         const route = routeForConcept(resolved);
         if (!route) {
            return match;
         }
         return `[${text}](${route}${tail})`;
      }
   );
