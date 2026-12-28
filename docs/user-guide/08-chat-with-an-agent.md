# Chat with an agent

Chat is the fastest way to get something done in a project. You ask a question in
plain language and an agent decides what to do: query a data source, run Python,
build a chart or notebook, or delegate to a specialist agent. The conversation
keeps the answer and the tool calls that produced it, so you can check how a result
was made.

## Start a conversation

Select **New Chat** in the sidebar, or **New Chat** on the Chats page. Before you
send the first message, check the three controls under the composer:

- **Data source** chooses the catalog the agent should query. Without a choice, it
  uses the session's default connection.
- **Model** chooses which model answers. The list comes from the model
  providers you have connected.
- **Ask first** is the Python approval mode. The agent pauses before running
  Python so you can approve or reject the code. **Auto execution** runs Python
  without pausing. New chats use the default from **Settings → Python
  Environment**. Changing it here applies only to this chat.

**Attach files** stages a data file for the conversation. The agent can query the
attachment alongside the selected data source, and the question is sent with the
files in one turn.

<!-- docs:capture 08-chat-with-an-agent#3 hash=52e3efd81082 -->
1. **New Chat** opens an empty conversation. The composer chooses the data source, the model, and the Python approval mode before the first message.
   ![New Chat opens an empty conversation. The composer chooses the data source, the model, and the Python approval mode before the first message.](assets/08-chat-with-an-agent/new-chat.png)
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
appear inline — for example **Run Sub Agent: SQL Agent** when the coordinator
delegates SQL, chart, notebook, or Python work. Expand a call to see the
specialist's response. Answers render Markdown, tables, and links, and the
composer stays pinned to the bottom so you can continue without scrolling back.

<!-- docs:capture 08-chat-with-an-agent#2 hash=50f1fc4725d2 -->
1. A session keeps the question, the answer, and the tool calls that produced it. Expand a delegation call to see the specialist's response.
   ![A session keeps the question, the answer, and the tool calls that produced it. Expand a delegation call to see the specialist's response.](assets/08-chat-with-an-agent/chat-detail.png)
2. Artifacts the run created — charts, data tables, notebooks, and images — open beside the conversation, so you can inspect the result without leaving the chat.
   ![Artifacts the run created — charts, data tables, notebooks, and images — open beside the conversation, so you can inspect the result without leaving the chat.](assets/08-chat-with-an-agent/chat-artifacts.png)
<!-- /docs:capture -->

Delegation calls name the specialist they run (for example **Run Sub Agent:
SQL Agent**), show the call's input and output token usage, and nest the
specialist's own tool calls underneath. Delegated steps reload with the
session, including sessions created before nested traces were stored.

## Context window and token usage

The ring in the chat header shows how much of the selected model's context
window the latest model call used. Hover over it for the breakdown:

- **Percentage used** — tokens in the model's current context, shown as a
  percentage and token count of the context window, with the label **Latest
  call (prompt + reply)**.
- **Last turn** — prompt and reply tokens for the coordinator's model calls in
  the latest turn.
- **Session total** — accumulated prompt and reply tokens across every agent
  and model call in the session.
- **Cache hit** and **Last turn cache** — cached input tokens, when the
  provider reports them.
- **Remaining** — tokens left in the context window.
- **Sub-agents** — token usage for each delegated specialist, when reported.

The ring turns amber at 80% of the context window and red at 95%; when the
model's context window is unknown, the header shows session token totals
instead of a percentage.

Long conversations stay inside the context window automatically: as the
conversation approaches the limit, the agent replaces older turns in the
model's context with a summary while keeping the most recent turns verbatim.
Compaction affects only what is sent to the model; the stored conversation
and its tool calls stay intact. For models with an unknown context window, the
agent folds and retries when the provider rejects an oversized request.

## Artifacts

<!-- docs:capture 08-chat-with-an-agent#4 hash=f7578720a98b -->
1. A session keeps the answer and the tool calls that produced it. Artifacts open beside the conversation, so the chart and its data are one click away.
   ![A session keeps the answer and the tool calls that produced it. Artifacts open beside the conversation, so the chart and its data are one click away.](assets/08-chat-with-an-agent/chat-chart.gif)
<!-- /docs:capture -->

When a run creates a chart, data table, notebook, or image, it becomes an artifact
of the session. The artifact panel opens beside the conversation with a tab per
artifact. A chart artifact shows **Chart**, **Data**, and **Metadata** tabs, and
**Edit** opens the same chart editor used elsewhere. Removing an artifact only
detaches it from the chat; the underlying file stays in the project.
