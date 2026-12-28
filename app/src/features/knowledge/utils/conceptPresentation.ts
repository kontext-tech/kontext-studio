import { formatDateTime, translate } from "@kontext-tech/i18n";
import type {
   OkfConcept,
   OkfConceptView,
   OkfProvenanceActor,
   OkfTrustTier
} from "@kontext-tech/schema";

// OKF v0.3 lifecycle vocabulary. The server normalizes legacy status values
// before returning concepts.
export const DRAFT_STATUS = "draft";
export const STABLE_STATUS = "stable";
export const DEPRECATED_STATUS = "deprecated";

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

const CONCEPT_TYPE_LABEL_KEYS: Record<string, string> = {
   "Metric": "conceptTypes.metric",
   "Entity": "conceptTypes.entity",
   "Join": "conceptTypes.join",
   "Golden Query": "conceptTypes.goldenQuery",
   "Table": "conceptTypes.table",
   "Reference": "conceptTypes.reference"
};

/** Localized display label for a concept type; unknown custom types pass through. */
export const getConceptTypeLabel = (type: string): string => {
   const key = CONCEPT_TYPE_LABEL_KEYS[type];
   return key ? translate("knowledge", key) : type;
};

/** Starter bodies for the most useful data-analysis concepts. */
export const getConceptTemplates = (): ConceptTemplate[] => [
   {
      key: "metric",
      label: translate("knowledge", "templates.metric.label"),
      type: "Metric",
      description: translate("knowledge", "templates.metric.description"),
      body: translate("knowledge", "templates.metric.body")
   },
   {
      key: "entity",
      label: translate("knowledge", "templates.entity.label"),
      type: "Entity",
      description: translate("knowledge", "templates.entity.description"),
      body: translate("knowledge", "templates.entity.body")
   },
   {
      key: "join",
      label: translate("knowledge", "templates.join.label"),
      type: "Join",
      description: translate("knowledge", "templates.join.description"),
      body: translate("knowledge", "templates.join.body")
   },
   {
      key: "query",
      label: translate("knowledge", "templates.query.label"),
      type: "Golden Query",
      description: translate("knowledge", "templates.query.description"),
      body: translate("knowledge", "templates.query.body")
   }
];

export const getConceptTitle = (concept: OkfConcept): string =>
   concept.title || concept.id || translate("knowledge", "concept.untitled");

const slugifyTitle = (title: string): string => {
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
const parseOkfDate = (value?: string | null): number | null => {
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

/** Whether the review date has passed; computed by the server. */
export const isStale = (concept: OkfConceptView): boolean => concept.stale;

/** Whether agents can retrieve this concept right now; computed by the server. */
export const isAgentVisible = (concept: OkfConceptView): boolean =>
   concept.agentVisible;

export const isDraftConcept = (concept: OkfConcept): boolean =>
   (concept.status || "").trim().toLowerCase() === DRAFT_STATUS;

export const getConceptStatus = (
   concept: OkfConcept
): { label: string; color: string } => {
   const raw = (concept.status || "").trim().toLowerCase();
   switch (raw) {
      case "":
      case STABLE_STATUS:
         return {
            label: translate("knowledge", "status.stable"),
            color: "green"
         };
      case DRAFT_STATUS:
         return {
            label: translate("knowledge", "status.draft"),
            color: "gold"
         };
      case DEPRECATED_STATUS:
         return {
            label: translate("knowledge", "status.deprecated"),
            color: "red"
         };
      default:
         return { label: raw, color: "orange" };
   }
};

export const getVerificationEvents = (
   concept: OkfConcept
): OkfProvenanceActor[] =>
   (concept.attestation?.verified ?? []).filter((event) => Boolean(event.by));

const latestOf = (
   events: OkfProvenanceActor[]
): OkfProvenanceActor | undefined => {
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
): OkfProvenanceActor | undefined =>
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
   event: OkfProvenanceActor
): boolean => {
   const generatedAt = parseOkfDate(concept.attestation?.generated?.at);
   const verifiedAt = parseOkfDate(event.at);
   if (verifiedAt === null) {
      return false;
   }
   return generatedAt === null || verifiedAt >= generatedAt;
};

export const getTrustTierPresentation = (
   concept: OkfConceptView
): { tier: OkfTrustTier; label: string; color: string } => {
   if (concept.trustTier === "human-reviewed") {
      return {
         tier: concept.trustTier,
         label: translate("knowledge", "trust.humanReviewed"),
         color: "green"
      };
   }
   return {
      tier: concept.trustTier,
      label: translate("knowledge", "trust.unverified"),
      color: "default"
   };
};

const UUID_PATTERN =
   /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

const ACTOR_SCHEME_KEYS: Record<string, string> = {
   human: "actor.user",
   team: "actor.team",
   process: "actor.process"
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
      const labelKey = ACTOR_SCHEME_KEYS[scheme];
      const label = labelKey ? translate("knowledge", labelKey) : scheme;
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
   return parsed !== null ? formatDateTime(parsed) : value;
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
