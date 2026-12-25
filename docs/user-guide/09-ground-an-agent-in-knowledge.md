# Ground an agent in knowledge

**Knowledge** is the project's curated business context: metric definitions,
entities, join rules, and golden queries that an agent can cite instead of
guessing. Each entry is a concept in the Open Knowledge Format (OKF), stored in
the project and projected into a search index for retrieval.

Curated concepts are different from the project files. A file is source material;
a concept is a reviewed statement about how the data should be interpreted. That
is why an agent can use it as context for SQL, charts, and explanations.

## What belongs in Knowledge

The catalog already owns **schema facts**: which tables exist, their columns,
types, and descriptions synced from the connection. A concept should not copy
those; it owns what the catalog cannot know:

- **Metric** — what the measure means, its business rules and exclusions, who
  approved it. Leave executable SQL to a **Golden query** concept.
- **Entity** — the grain of a dataset, its business meaning, and the rules that
  the schema cannot express. Point it at the catalog asset with a resource URL
  instead of pasting the column list.
- **Join** — why an approved relationship between datasets is safe:
  cardinality, deduplication, and caveats.
- **Golden query** — a reviewed, runnable SQL query the agent can reuse.

Set the **Resource URL** to `kontext://catalog/<connection>/<namespace>/<table>`
(percent-encode spaces in the connection name, for example `My%20Conn`) to link
an entity or metric concept to a catalog table. Retrieval then combines your curated note
with the live catalog description and columns in the search index — the durable
concept file stays free of copied schema and never goes stale when the table
changes. Agents use catalog tools for schema and curated concepts for meaning,
rules, and trust.

## Browse concepts

Open **Knowledge** in the project sidebar. Concepts are grouped by folder (the
first segment of the concept ID) and each row shows the type, lifecycle status,
trust tier, tags, and last verification date.

The filter above the list switches between **All**, **Needs review**, and
**Agent-visible**. Draft concepts and stale concepts appear in a **Needs
review** card at the top with a one-click **Verify** button, because agents do
not receive them until a person verifies them. **Agent-visible** shows exactly
what retrieval can serve right now. The search box filters by title, id, type,
description, tags, and body.

<!-- docs:capture 09-ground-an-agent-in-knowledge hash=b734c17a101c -->
1. **Knowledge** holds the curated concepts an agent can cite: metric definitions, entities, joins, and golden queries. Each concept carries a type, status, tags, and the last verification date.
   ![Knowledge holds the curated concepts an agent can cite: metric definitions, entities, joins, and golden queries. Each concept carries a type, status, tags, and the last verification date.](assets/09-ground-an-agent-in-knowledge/knowledge-list.png)
<!-- /docs:capture -->

## Create or edit a concept

When nothing is stored yet, the empty state offers starter templates: **Metric**,
**Entity**, **Join**, and **Golden query**. Each template fills in the type and a
body skeleton for that concept's job (definition and rules, grain and meaning,
join rationale, or runnable query). **New Concept** opens an empty editor.

The editor keeps the essentials in front:

- **Title** is the human-readable name. For a new concept the **Concept ID**
  (the stable file path, for example `metrics/revenue`) is derived from it and
  stays editable. Agents and links use the ID, so keep it readable and don't
  reuse it for a different meaning.
- **Type** groups the concept: `Metric`, `Entity`, `Join`, `Golden Query`, or
  your own value. OKF accepts any type.
- **Status** controls the lifecycle: `stable` is ready for agents, `draft` is
  awaiting review, and `deprecated` is kept for history.
- **Body** is Markdown, with a **Write / Preview** toggle. Put the definition or
  rule here — meaning, grain, exclusions, caveats — not a copy of the table's
  columns, which the catalog owns. Link related concepts with ordinary Markdown
  links such as `[Orders](/entities/orders.md)`; links to concepts that exist
  open them.

**More options** holds the rest: description, tags, **Review by** (the OKF
`stale_after` date — after it the concept is marked **stale** and agents stop
using it until it is verified again), **Resource URL** (a
`kontext://catalog/<connection>/<namespace>/<table>` link to the catalog asset,
or an external URL such as a dashboard), and **sources**. A source is where the
content comes from (URL or path, optional id and title); use its id in a
footnote such as `[^handbook]` to cite a specific claim.

Every save updates the durable concept store and the knowledge index together,
so an agent sees the change on its next run. Agents can also save concepts
during a chat; those arrive as **draft** and appear under **Needs review**
until a person verifies them.

## Trust and verification

OKF v0.3 separates *who wrote* a concept from *who confirmed* it:

- **Generated** records the actor and time of the last meaningful content edit.
  Kontext stamps this automatically: human edits use `human:<id>` and agent
  saves use `kontext-agent/1.0`.
- **Verified** is a list of checks. Each click of **Verify** appends
  `{ by: human:<id>, at: now }`, promotes a draft to `stable`, and refreshes the
  review date. Editing the content does not mark it verified again.

From those two fields the concept's **trust tier** is computed: **Unverified**
(no current check), **Machine-confirmed** (a current non-human check such as a
process or team), or **Human-reviewed** (a current `human:` check after the last
content change). A verification recorded before the last edit is shown as
"before last change" and does not count toward the tier. Agents receive only
concepts that are current (`stable`) and fresh; their search results also say
when matching drafts or stale concepts were held back so the agent can ask you
to review them.

<!-- docs:capture 09-ground-an-agent-in-knowledge#2 hash=6efa585e6ec0 -->
1. **New Concept** opens the editor: id, type, status, title, description, tags, body, and the freshness window. The id is the stable path agents and links use.
   ![New Concept opens the editor: id, type, status, title, description, tags, body, and the freshness window. The id is the stable path agents and links use.](assets/09-ground-an-agent-in-knowledge/concept-editor.png)
<!-- /docs:capture -->

## Read a concept

A concept page renders the Markdown body (resolving links between concepts),
then lists its sources and its provenance: the trust tier, who generated it and
when, every verification with its date, the review date, and the resource it
describes. **Verify**, **Edit**, and **Delete** are in the page actions. A stale
or superseded concept shows a banner at the top, with a link to the replacement
concept when one is recorded. The **concept id** is shown at the bottom for use
in links and agent context.

<!-- docs:capture 09-ground-an-agent-in-knowledge#4 hash=1fc2dc77446f -->
1. A concept page renders the Markdown body and records where it came from: the generating actor, the people who verified it, its sources, and when it should be reviewed again.
   ![A concept page renders the Markdown body and records where it came from: the generating actor, the people who verified it, its sources, and when it should be reviewed again.](assets/09-ground-an-agent-in-knowledge/knowledge-detail.png)
<!-- /docs:capture -->

## Move knowledge between projects

**Export** downloads the project's concepts as an OKF v0.3 bundle (`.tar.gz`),
including a root `index.md` that carries the bundle title, description, and
license. **Import** reads a bundle into the current project and first shows a
preview: how many concepts are new and which existing concepts will be
overwritten, plus any notes about the bundle. Non-concept Markdown files are
skipped with a note instead of failing the import, and broken or non-standard
concepts are listed without blocking the rest. This is the supported way to
promote a reviewed set of concepts from one project to another.

## Project documents

Agent discovery also covers uploaded project documents. Kontext extracts text
from Markdown (`.md`, `.markdown`), PDF, plain text (`.txt`), SQL, and YAML
(`.yaml`, `.yml`) files. Data-lake files (CSV, TSV, Parquet, JSON, JSONL, Excel)
and binary files such as images, Draw.io files, notebooks, charts, and data
tables are stored in the project but not indexed as documents. The Knowledge
page lists curated OKF concepts only; the agent's discovery tool searches
tables, curated concepts, and project documents together.
