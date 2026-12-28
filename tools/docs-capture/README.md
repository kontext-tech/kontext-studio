# Docs capture

Screenshots, clips, and chat transcripts for the user guide, the README demo,
and the site home page. Every command starts an isolated Kontext stack (API plus
Vite dev server) under a temporary HOME, seeds the fixtures in `fixtures.mjs`,
and writes into `docs/user-guide/`, `.github/assets/`, and
`docs-site/public/media/`.

```bash
pnpm docs:capture                       # screenshots, guide blocks, and the report
pnpm docs:capture --only screen:files   # one page or story
pnpm docs:media                         # GIF/MP4 clips for media stories
pnpm docs:check                         # coverage, links, images, hashes
pnpm docs:check --write                 # refresh inventory.generated.json, then check
```

## Recording needs a model

Normal captures replay committed chat transcripts by inserting the exact rows a
real run wrote, so they are deterministic and need no credential. Two commands
talk to a live model instead:

```bash
pnpm docs:record --only music-store     # record a chat transcript
pnpm docs:live [--only light|dark|both] # record the home-page hero
```

They read `OLLAMA_CLOUD_API_KEY` from `.env.docs.local` (copy
`.env.docs.example`). The key stays in the capture process: it is posted to the
local API, never rendered, and `sanitizeTranscript` refuses to write a
transcript that still contains a credential.

`record` only covers conversations the server finishes on its own. The map
conversation runs a Python block, and Python pauses the run until the app
executes it — a decision the UI makes (auto execution). Record that one through
the UI with `docs:live`; `record` refuses it rather than saving a half-built
turn.

A recording needs the job worker — the agent's SQL and Python tools run as
queued jobs — so `record` and `live` start one and wait for it to go idle.

## Re-recording the map hero

`pnpm docs:live` drives a real conversation through the UI with Playwright's
video recorder, so the clip shows the agent building the notebook rather than a
finished one: blocks stream into the artifact panel, the SQL result fills in,
the Python block runs, and the map draws. It then switches the chart's palette
to Viridis through the Edit Chart modal, so the clip ends on the same map in a
different ramp. The command opens the chat session itself — on the seeded
catalog connection and with Python auto execution, both of which the composer
would otherwise ask for — opens the notebook panel the moment the agent creates
it, and cuts the clip from there, speeding the run up to about twenty seconds so
the map — not the agent thinking — fills the second half. It writes:

- `docs-site/public/media/map-notebook-{light,dark}.mp4` and `-poster.png`,
  the files `docs-site/src/content/docs/index.md` embeds;
- `transcripts/chat/au-map.json`, the sanitized conversation;
- `fixtures/notebooks/population-notebook.json`, the notebook the run produced,
  seeded as `population-by-state.kontext` so the transcript has its artifact.

The conversation is `MAP_CHAT_QUESTION` in `fixtures/chat.mjs`. The map needs
ABS region ids to join on, which Chinook does not carry, so the fixture set
also loads `fixtures/abs/au-sa3-erp-2025.csv` as `au_sa3_population`
(regenerate it with `fixtures/generate_abs_sa3.py`).

Video colour is baked in, so light and dark are two separate runs and their
prose differs slightly. Run it before a release when the chat UI changes, check
both clips and posters, then commit the media, transcript, and notebook
together. Keep `DOCS_KEEP_RUN=1` set to keep the temporary run directory
(`api.log`, the seeded database) for debugging a failed take.

## Localized user guide

English is the source of truth. Additional user-guide locales live in
`docs/<locale>/user-guide/` using the same page filenames as the English guide
(for example `docs/zh/user-guide/01-install-and-start.md`). Locales are
registered in `locales.mjs`; developer reference docs remain English-only.

- **Pages** are optional per locale. The docs site falls back to the English
  page for any localized page that does not exist. Translated pages can add
  metadata in `pages.mjs` under `translations["zh-CN"]` (`title`, `summary`);
  when omitted, the page title comes from its H1 and the summary falls back to
  English.
- **Story captions** live on the story as
  `translations["zh-CN"] = { caption?, steps: { <stepId>: { caption } } }`.
  `caption` covers media stories; `steps` covers screen and flow steps.
- **Generated blocks** are written into each existing localized page by
  `pnpm docs:capture` (and media clips by `pnpm docs:media`). `pnpm docs:check`
  requires a localized story translation before a localized page can contain a
  generated block, and verifies block hashes and links in every locale.
- **Screenshots** are reused from the English guide until localized captures
  are added. Place localized screenshots under
  `docs/<locale>/user-guide/assets/` to overlay them in the docs site.
