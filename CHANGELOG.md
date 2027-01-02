## ts-packages-v0.272.0 (2027-01-02)

### Feat

- **chat**: unify chat data sources with in-memory DuckDB sessions (#182)
- **agentic**: add chart config schema tool and prune notebook dead code (#174)
- **chat**: make scope modal schema/table only (#170)
- **chat**: add data source picker and simplify project sidebar
- **chat**: simplify transcript and artifact UX (#169)

### Fix

- **models**: resolve custom model ids from live connections (#180)
- reduce checkpoint writes and validate context window
- **chat**: clear working state when a run errors
- **agentic**: avoid false-positive truncation detection
- **agentic**: guard context loops and persist session checkpoints

### Refactor

- **agentic**: route remaining chat services through provider
- **agentic**: require provider chat-session capability
- simplify notebook and agentic flows
- **agentic**: simplify compaction to provider-reported usage
- **agentic**: remove duplicate notebook tool paths (#177)
- **notebook**: deduplicate Python notebook tool code (#176)
- **agentic**: remove dead code in Python notebook tools (#175)
- remove dead code and consolidate duplication (#173)
- **agentic**: replace ephemeral tables with session workspace (#172)
- **notebook**: simplify settings to a single drawer (#171)

## ts-packages-v0.271.2 (2026-12-31)

### Fix

- **banking-data**: repair sample config and vary statuses (#167)

## ts-packages-v0.271.1 (2026-12-30)

### Fix

- **sample-data**: select dataset profile for sample project (#165)
- **banking-test-data**: resolve dataset version without importing tooling (#164)

## ts-packages-v0.271.0 (2026-12-30)

### Feat

- **banking-test-data**: add synthetic banking test dataset and data source (#162)

## ts-packages-v0.270.1 (2026-12-29)

### Refactor

- repository cleanup, dead-code removal, and deduplication (#149)

## ts-packages-v0.270.0 (2026-12-29)

### Feat

- **i18n**: add Simplified Chinese localization (#146)

## ts-packages-v0.269.3 (2026-12-28)

### Feat

- **chat**: generate chat session titles from the first reply (#143)
- **settings**: add default code execution mode (#138)

### Fix

- **chat**: correct context usage breakdown and member compaction (#142)
- **agent**: surface stacked chart default to chart agent (#141)
- **agent**: persist generated images and bound tool results (#135)

### Refactor

- **agent**: simplify agentic modules and chart tools (#140)
- **ui**: simplify copy, remove dead UI, fix setup panel (#139)
- **chat**: remove starter prompts from new chat page (#137)

## ts-packages-v0.269.2 (2026-12-28)

### Refactor

- **agent**: replace Agno with in-repo agent runtime (#133)

## ts-packages-v0.269.1 (2026-12-27)

### Fix

- **chat**: prevent notebook streaming freezes and delegated HITL retries (#131)

## ts-packages-v0.269.0 (2026-12-27)

### Feat

- **chat**: auto-compact long sessions and show context usage (#128)

### Fix

- **chart**: correct number formatting across axes and tooltips (#127)

### Refactor

- **agent**: replace Team with explicit coordinator delegation (#129)

## ts-packages-v0.268.0 (2026-12-26)

### Feat

- **settings**: add settings hub with file access grants (#124)
- **knowledge**: upgrade OKF to v0.3 with trust workflow (#122)
- **query**: add in-place refresh for query-backed artifacts (#109)

### Fix

- **catalog**: repair native SQL scope and legacy catalog rows (#112)

### Refactor

- **workspace**: simplify features and remove dead plumbing (#123)
- trim remaining local workspace surfaces (#121)
- streamline local analysis workflows and docs (#113)
- trim low-value features for local analysis focus (#111)
- **chat**: remove redundant evidence and object segment UI (#108)

## ts-packages-v0.267.0 (2026-12-12)

### Feat

- guide setup and surface the evidence behind answers (#95)
- **app**: drop the home hero image (#85)
- **docs-capture**: end the map hero on a palette switch (#80)
- **map**: chart the docs hero at state level (#78)
- **docs-capture**: record the map hero from a live agent run (#77)
- add Australia-only choropleth map chart type (#72)

### Fix

- **data**: reuse one trigger when concurrent runs create duplicates (#79)
- **map-data**: re-pin the republished LGA 2025 boundary archive (#75)

## ts-packages-v0.265.1 (2026-11-21)

### Refactor

- remove orphaned project events read API (#61)

## ts-packages-v0.266.0 (2026-11-29)

### Feat

- add Australia-only choropleth map chart type (#72)

## ts-packages-v0.265.1 (2026-11-21)

### Refactor

- remove orphaned project events read API (#61)

## ts-packages-v0.265.0 (2026-11-15)

### Feat

- **desktop**: dispatch test builds from any ref; fix Windows emoji crash (#38)

### Fix

- **studio**: make telemetry opt-in; pyright-clean stdio reconfigure (#41)
- **ts**: make shared package build scripts cross-platform (#37)

### Refactor

- **py**: trim provider SDKs, bundle payload, and runtime diagnostics (#44)

## ts-packages-v0.264.0 (2026-11-14)

### Feat

- **release**: windows_upload input, restore windowsUpload desktop input (#35)
- **desktop**: add Windows x64 NSIS installer lane to desktop release (#34)
- **app**: prompt first-open Python environment setup (#33)

### Refactor

- naming consistency and structural cleanup (#32)

## ts-packages-v0.263.1 (2026-11-08)

### Fix

- persist paused agent runs and explain the Gatekeeper block (#23)
- **desktop**: ship Apple Silicon DMGs only (#22)

## ts-packages-v0.263.0 (2026-11-08)

### Feat

- **desktop**: add macOS app with a bundled Python runtime (#20)

## ts-packages-v0.262.0 (2026-11-08)

### Feat

- **docs**: add notebook demo and AI chat hero clips (#16)
- **docs**: add recorded clips for the guide and docs home (#14)

## ts-packages-v0.261.3 (2026-11-07)

### Fix

- **local**: serve bundled public assets and print the launch URL last (#13)
- **release**: stop leaving stale artifacts after a bump (#12)

## ts-packages-v0.261.2 (2026-11-07)

### Fix

- **packaging**: ship the agent harness entry point in the unified wheel (#11)
- **release**: give the PyPI dispatch lookup a repository (#10)

## ts-packages-v0.261.1 (2026-11-07)

### Feat

- initial commit

### Fix

- **release**: let cz bump update app/package.json (#9)
- **packaging**: cap kontext-studio to Python <3.15 (#8)
- **release**: extract the matching changelog section for release notes
- **docs**: match the current docs site title in the smoke test
- **release**: pass the repository to gh release commands
