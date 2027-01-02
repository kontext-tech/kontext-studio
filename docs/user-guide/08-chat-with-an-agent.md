# Chat with an agent

Ask a question in plain language, and an agent decides what to do: query data,
run Python, build a chart or notebook, or delegate to a specialist. The
conversation keeps the answer and the tool calls that produced it, so you can
check how a result was made.

## Start a conversation

Select **New Chat** in the sidebar, or **New Chat** on the Chats page. Before you
send the first message, check the two controls under the composer:

- **Model** chooses which model answers. The list comes from the model
  providers you have connected.
- **Ask first** is the Python approval mode. The agent pauses before running
  Python and shows the code for review inline on the pending tool call.
  **Auto execution** runs Python without pausing. New chats use the default
  from **Settings → Python Environment**. Changing it here applies only to
  this chat.

Every chat can query the lakehouse and every enabled data source in the project
using catalog-qualified table names such as `banking.main.transaction` (see
[Connect a data source](03-connect-a-data-source.md)).

**Attach files** stages a data file for the conversation. The agent can query the
attachment alongside the project data, and the question is sent with the files
in one turn.

<!-- docs:capture 08-chat-with-an-agent#3 hash=a4f0da30cf5b -->
1. **New Chat** opens an empty conversation. The composer chooses the model and the Python approval mode before the first message; every chat can query all project data sources.
   ![New Chat opens an empty conversation. The composer chooses the model and the Python approval mode before the first message; every chat can query all project data sources.](assets/08-chat-with-an-agent/new-chat.png)
2. **Attach files** stages a data file for the conversation so the agent can query it alongside the project data.
   ![Attach files stages a data file for the conversation so the agent can query it alongside the project data.](assets/08-chat-with-an-agent/chat-attachment.png)
<!-- /docs:capture -->

## Example prompts

The same conversation can explore a project, write SQL, and build output. Some
prompts to start from:

- **Suggest an agenda** — "Suggest three questions based on the data in the project."
- **Inspect the project** — "How many tables are in the lakehouse?"
- **Write SQL** — "Write a query to show transaction volume by year and month."
- **Run the query** — "Execute the above query with a reasonable limit for previewing results."
- **Ask a data question** — "Which age group has the highest number of customers?"
- **Create a notebook** — "Create a notebook to visualise customer demographics by age band and country."

## Conversations

Every session is saved with its title and last-updated time. Open **Chats** to
search conversations, open one, or delete it.

<!-- docs:capture 08-chat-with-an-agent hash=f9c609313dd7 -->
1. **Chats** lists every conversation in the project. Search by name, open one to continue it, or delete it.
   ![Chats lists every conversation in the project. Search by name, open one to continue it, or delete it.](assets/08-chat-with-an-agent/chat-sessions.png)
<!-- /docs:capture -->

## Inside a conversation

A session keeps the question, the answer, and the steps in between. Tool calls
appear inline as summary rows — for example **Delegated to SQL Agent** when the
coordinator delegates SQL, chart, notebook, or Python work. Select a row to see
its arguments, result preview, or nested steps; consecutive completed tool calls
collapse into one group. Reasoning appears in a collapsible block, and answers
render Markdown, tables, and links. The composer stays pinned to the bottom so
you can continue without scrolling back.

<!-- docs:capture 08-chat-with-an-agent#2 hash=b515ac757ebb -->
1. A session keeps the question, the answer, and the steps in between. Tool calls appear as summary rows; expand a delegation to see the specialist's trace.
   ![A session keeps the question, the answer, and the steps in between. Tool calls appear as summary rows; expand a delegation to see the specialist's trace.](assets/08-chat-with-an-agent/chat-detail.png)
2. The artifact panel groups outputs by type — notebooks, charts, data tables, and images — beside the conversation, with one viewer at a time.
   ![The artifact panel groups outputs by type — notebooks, charts, data tables, and images — beside the conversation, with one viewer at a time.](assets/08-chat-with-an-agent/chat-artifacts.png)
<!-- /docs:capture -->

Delegation rows name the specialist they run (for example **Delegated to SQL
Agent**) and nest the specialist's own steps underneath. While a delegation is
running, its live steps stay in view; when it completes, the row collapses and
shows the step count. Expanding a completed call shows the task prompt first,
followed by the specialist's trace and token usage. Delegated steps reload with
the session, including sessions created before nested traces were stored.

## Context window and token usage

The ring in the chat header shows how much of the selected model's context
window the latest model call used. Hover over it for the breakdown:

- **Percentage used** — tokens in the model's current context, shown as a
  percentage and token count of the context window, with the label **Latest
  call (prompt + reply)**.
- **Last turn** — prompt and reply tokens for the coordinator's model calls in
  the latest turn.
- **Last turn cache** — cached input tokens for the coordinator in the latest
  turn, when the provider reports them.
- **Sub-agents (session)** — token usage for each delegated specialist across
  the session, when reported. Each sub-agent has its own separate context.
- **Session total** — accumulated prompt and reply tokens across every agent
  and model call in the session.
- **Cache hit** — cached input tokens across the session, when the provider
  reports them.

The ring turns amber at 80% of the context window and red at 95%; when the
model's context window is unknown, the header shows session token totals
instead of a percentage.

When a conversation nears the context limit, the agent replaces older turns
with a summary while keeping recent turns verbatim. This affects only what is
sent to the model; the stored conversation and tool calls stay intact. For
local providers, set **Context window** on the model provider to the context
length the server actually loads the model with (for example LM Studio Context
Length or Ollama `num_ctx`); an empty field uses the model catalog value. If
the provider rejects an oversized request, the agent compacts and retries once.
Repeated identical tool calls are warned and then stopped by the loop guard.

## Artifacts

<!-- docs:capture 08-chat-with-an-agent#4 hash=6bd07a3d49a2 -->
1. A session keeps the answer and the tool calls that produced it. The artifact panel opens beside the conversation, so the chart and its data are one click away.
   ![A session keeps the answer and the tool calls that produced it. The artifact panel opens beside the conversation, so the chart and its data are one click away.](assets/08-chat-with-an-agent/chat-chart.gif)
<!-- /docs:capture -->

When a run creates a chart, data table, notebook, or image, it becomes an artifact
of the session. The artifact panel opens beside the conversation with a grouped
list of notebooks, charts, data tables, and images, and a single viewer for the
active artifact; the panel header names the active artifact. Selecting an item
switches the viewer, and groups can be collapsed. Intermediate data tables are
added without taking over the panel. A chart artifact shows **Chart**, **Data**,
and **Metadata** tabs, and **Edit** opens the same chart editor used elsewhere.
Removing an artifact only detaches it from the chat; the underlying file stays
in the project.
