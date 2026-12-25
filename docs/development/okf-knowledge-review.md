# OKF knowledge feature — review against the upstream spec

Status: review written 2026-12-23; P0–P2 implemented on branch
`feat/okf-v0.3-knowledge` unless noted below.

Deferred from this pass: a runnable golden-query / attested-computation action
(the `Golden Query` template stores SQL, but running it from the concept page
is not implemented) and `log.md` history on concept changes (existing `log.md`
files are skipped, not rewritten). The Knowledge list uses a client-side
filter over loaded concepts rather than the server search endpoint.

A follow-up simplification pass trimmed non-essential surface: one-hop
related-concept expansion in search was removed, the server `includeAll`
search flag and unused TS helpers were dropped, `validate_bundle` now checks
only reserved files (concept parsing warnings come from `load_bundle`), and
lifecycle status classification is centralized in one place per language.
Trust tiers are computed in Python and reported to the agent through the
search tool message.

Boundary alignment: the Iceberg/connection catalog remains the system of
record for physical schema; OKF concepts own meaning, grain, rules, approved
joins, golden queries, and trust. Concept templates and the user guide no
longer ask for column lists; a concept links a catalog table with
`resource: kontext://catalog/<connection>/<namespace>/<table>`, and
`CatalogIndexService.index_okf_concepts` hydrates the live catalog description
and columns into the disposable index document only. Apache Ossie is
deliberately not adopted for now; OKF remains the semantic/knowledge layer.

## 1. What exists today

- **Model** (`ts/schema/src/core/domains/knowledge/okf.ts`, generated Pydantic
  models): `type`, `title`, `description`, `resource`, `tags`, `status`,
  `timestamp`, `body`, and an `attestation` family (`generated`, `verified[]`,
  `stale_after`, `sources[]`, plus loose `runtime`/`parameters`/`computation`/
  `executor`/`attester`/`usage_window`). Also two non-spec top-level keys:
  `id` and `metadata`.
- **Serialization / bundles** (`py/kontext-okf`): markdown + YAML frontmatter,
  durable store at the project `.okf/` folder, generated `index.md` at every
  directory, `okf_version: "0.2"`, export/import of `.tar.gz` bundles,
  conformance validation, and unknown-key preservation.
- **Retrieval**: concepts are projected into the LanceDB `knowledge` scope and
  searched by `CatalogIndexService.search_knowledge`. A trust gate
  (`kontext.okf.trust`) drops `draft`/`pending`/`deprecated`/retired statuses
  and past `stale_after` before results reach the agent.
- **Agent tools** (`KnowledgeTools`): `search_knowledge` and
  `save_knowledge_concept`; `discover` also searches concepts alongside tables
  and documents.
- **UI**: Knowledge list (flat table, client-side substring filter), concept
  detail (body + attestation card), editor modal (id, type, title,
  description, tags, status, stale-after, body), bundle export/import.
- **User guide**: `docs/user-guide/09-ground-an-agent-in-knowledge.md`.

## 2. Where it diverges from the upstream spec (v0.3)

| # | Area | Gap found | Spec (v0.3) | Fix |
| --- | --- | --- | --- | --- |
| 1 | Spec version | Hard-coded `0.2`; v0.2 validation and comments | v0.3: relative paths resolve from file dir; only current verifications count | Declared `0.3`; conformance updated |
| 2 | `.md` without `type` | Whole bundle rejected | §3.2/§11.1: not a concept; bundle stays conformant | Skipped with a warning |
| 3 | Unknown `status` | Treated as fresh | §5.4: not `stable`; excluded from current knowledge | Excluded |
| 4 | Malformed `stale_after` | Treated as fresh | §5.5/§11.2: MUST NOT be treated as fresh | Treated as stale |
| 5 | Stale boundary | Compared calendar dates | Stale when `now >= stale_after` | Instant comparison |
| 6 | `verified` events | `at` optional; UI used list order | Requires `by` and `at`; latest is max `at`; ignore malformed | Latest by `at`; no-date ignored in tiers |
| 7 | Trust tiers | Not computed | §5.3 from current events only | Computed in Python and TS; shown and passed to agents |
| 8 | `superseded_by` | Not modeled | §5.4: follow to the replacement | Modeled; search follows it |
| 9 | Bundle metadata | Root `index.md` rewritten with only `okf_version` | §8.1: keep `title`/`description`/`license` | Preserved on load/write/export |
| 10 | Non-spec keys | Wrote `id` and `metadata` | Extensions named `x-<producer>-<name>`; identity is the file path | `id` not written; metadata as `x-kontext-metadata` |
| 11 | List-field leniency | Scalar `tags` or single mapping failed parsing | §11.2: accept one item as a list of one | Normalized on read |
| 12 | `team:` actor | Only `User:`/`ServiceAccount:` mapped | §7 adds `team:<id>`; non-`human:` is not human | Non-human in tiers |

## 3. Correctness and data-loss risks found

These are not spec issues, but they undermine the feature:

1. **One bad concept blanks (and then wipes) the store.** `OkfConceptStore.list_concepts`
   swallows any load error and returns `[]`. `upsert_concepts` then treats the
   store as empty and rewrites the bundle with only the new concept — every
   other concept is deleted. The list page also silently shows an empty table.
   Fix: per-file tolerant parsing in `load_bundle` (collect warnings, skip
   bad files), surface warnings in the UI, and never rewrite the bundle from a
   partial read.
2. **Path traversal via concept id.** `PUT /catalog/okf/concepts/{concept_id:path}`
   accepts any id and `write_bundle` does `root.joinpath(*id_parts)`. Ids
   containing `..` can escape `.okf/`. Validate ids (lowercase slug path,
   no leading `/`, no `..`, no `.md` suffix) at the API and store boundary.
3. **Human edits carry no provenance.** Concepts created or edited in the UI
   have no `generated` actor (the client sends `verified: []` and no
   `generated`). The server should stamp `generated: {by: human:<auth user>, at: now}`
   when content changes, and own `verified` through an explicit Verify action
   rather than trusting client-sent verification arrays.
4. **Silent overwrite on import.** Import upserts by id without telling the user
   which existing concepts will be replaced. Add a dry-run/preview (new vs
   replaced) and confirm.
5. **Agent saves are immediately `stable`, unverified, with UUID ids.**
   `KnowledgeTools.save_knowledge_concept` passes `concepts/<uuid>` and
   `save_agent_concept` sets `status: stable`. This bypasses the review loop the
   trust fields exist for, creates unreadable ids, and cannot update an existing
   concept (only add duplicates). Save as `draft`, slug the id from the title,
   accept an optional concept id to update, record sources, and make it reviewable.

## 4. Recommendations

### P0 — trustworthy foundation

1. **Move to OKF v0.3.**
   - Declare `okf_version: "0.3"` and update conformance to §11.1 (non-concept
     `.md` files are skipped with a note, not rejected).
   - Accept single-item and scalar list fields (§11.2); accept date-only
     timestamps for v0.3 and keep v0.2 fallback for unversioned bundles.
   - Exclude unknown statuses from current-knowledge filtering; treat
     unparseable `stale_after` as stale and show it as malformed.
   - Add `superseded_by` to the model; when a search hits a deprecated concept,
     follow the path and present the replacement instead.
   - Stop writing `id` and `metadata`; move internal metadata to
     `x-kontext-metadata` (and keep reading old bundles).
2. **Compute trust tiers in `kontext.okf.trust`** (one function, used by both
   retrieval and UI): current events are those with `at >= generated.at`;
   `human:` → human-reviewed, other current events → machine-confirmed, none →
   unverified. Expose the tier on concept responses and search hits, filter on
   it where useful, and show it in the list and detail pages.
3. **Make the store resilient** (per-file parse warnings, no wipe on partial
   read, surface parse problems in the Knowledge page) and **validate concept
   ids** against traversal.
4. **Server-stamp provenance.** On UI upsert from a human session set
   `generated.by = human:<auth id>`/`at` when the content changed; add a
   "Verify" action that appends `{by: human:<auth id>, at: now}` and refreshes
   `stale_after`. Detail page shows the tier, the latest verification (by `at`),
   and "verified before the last change" for earlier events.
5. **Agent save becomes a draft workflow.** Save agent-authored concepts as
   `draft`, slug ids from titles, accept `concept_id` (update), `sources`,
   `resource`; never auto-promote to `stable`. Add a "Drafts to review" queue in
   the Knowledge list where a human reviews and verifies.

### P1 — what makes it actually useful for a data-analysis agent

1. **Richer search results for the agent.** On each hit, include trust tier,
   staleness, latest verification, and the concept's path. Expand results with
   1-hop linked concepts (links already express relationships per §6) so
   retrieving a metric also brings its entity/join/golden-query docs. Report
   when matches were excluded as draft/stale ("2 draft concepts for this term
   are awaiting review") so the agent can ask the user instead of guessing.
   Add `get_knowledge_concept(id)` so exact ids are cheap.
2. **Surface sources and provenance in the UI.** Add a sources editor
   (resource, id, title), the `resource` field, a Sources card on the detail
   page, and footnote rendering so `[^id]` claims link to sources as the spec
   intends. Today sources are modeled but invisible and uneditable.
3. **Resolve concept links in the rendered body.** `/tables/orders.md` and
   `./orders.md` should navigate to the concept page (applying v0.3 relative
   resolution); unknown targets render muted as "not yet written" (broken links
   are valid OKF).
4. **Give concepts something executable.** For a data-analysis agent the
   highest-value concept is a golden query. Support a `# Computation` fenced
   block (or `x-kontext-query` with dialect) on a `Query`/`Attested Computation`
   concept, show it in the detail page with a "Run" action, and return it to the
   agent as a runnable definition. This is also the natural seam for Ossie's
   query interface later.
5. **Cite and cite-back.** Tell agents in the instruction set to cite the
    concept id and verification date when using curated knowledge (e.g.
    "revenue per `metrics/revenue` (human-reviewed, verified 2026-12-01)"), and
    have the chat UI render concept ids as links to the concept page.

### P2 — user-friendliness and interop

1. **Knowledge page UX.**
    - Use the server's hybrid search (`GET /catalog/okf/concepts/search`,
      currently unused by the UI) with an "include drafts/stale" toggle so the
      page matches what the agent retrieves; keep the local filter as a fallback.
    - Group by path prefix (folders) or filter by type/status/tier; show counts
      and an empty state with starter templates (Metric, Entity, Join, Golden
      Query).
    - A badge for "unverified", "stale", "draft" and a review queue.
2. **Editor UX.**
    - Auto-generate the id slug from the title for new concepts (editable),
      validate it, and offer a type combobox of common types while allowing
      custom values.
    - Markdown preview; per-type body templates (`# Definition`, `# Schema`,
      `# Examples`, `# Computation`).
    - Human-readable stale date everywhere (detail page currently shows the raw
      ISO string); a default freshness window (e.g. 90 days) when the user opts in.
    - Expose resource and sources; explain the three statuses and the trust tier
      in plain language; show who verified and when.
3. **Bundle interop.**
    - Preserve root `index.md` frontmatter (`okf_version`, `title`, `description`,
      `license`) across regeneration and export; set sensible defaults on export.
    - Accept bundles with non-concept `.md` files (skip with warnings) and
      `.zip`/folder uploads; preview import (new vs replaced concepts) with
      confirmation.
    - Preserve `log.md` through round trips, and append a dated entry on
      concept changes (OKF §9) so the bundle carries its own history.
4. **Docs.** Update `docs/user-guide/09-ground-an-agent-in-knowledge.md` for the
    trust tiers, verification, draft-review workflow, and templates; note that
    document search is part of `discover`, while the Knowledge page lists
    curated concepts.

## 5. Quick comparison at a glance

| Capability | Kontext today | OKF v0.3 | Recommended state |
| --- | --- | --- | --- |
| Portable concept files + bundles | Yes (v0.2) | v0.3 | v0.3 |
| Provenance (`generated`, `sources`) | Modeled; UI-created concepts lack `generated`; sources not edited/shown | First-class | Stamped by server; editable and shown |
| Trust (`verified`, tiers) | Stored; no tiers; UI shows names only | Tier from current events | Tier computed, shown, passed to agent |
| Lifecycle (`status`, `stale_after`, `superseded_by`) | Status + stale; superseded missing; unknown/malformed handling inverted | Defined | Conformant, with superseded lookup |
| Freshness/trust gate for retrieval | Yes | Consumer may filter | Yes, plus exclusion signal to the agent |
| Executable knowledge | No (prose only) | Attested Computation | Lite computation / golden query |
| Agent save loop | Yes, but saves `stable` with UUID id | Producer choice | Draft by default, slug id, updatable |
| Bundle metadata, `log.md`, lenient parsing | Partial / strict | Defined | Preserved and lenient |
