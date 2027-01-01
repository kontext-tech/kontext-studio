"""Shared instruction builders for agentic roles."""

from __future__ import annotations

import sys
from textwrap import dedent

from kontext.common.python_execution.policy import (
    DISTRIBUTION_TO_IMPORT_NAME,
    MANAGED_VENV_PACKAGES,
    OPTIONAL_VENV_PACKAGES,
)


def dedupe_lines(*groups: list[str]) -> list[str]:
    """Return non-empty instruction lines with stable de-duplication."""
    seen: set[str] = set()
    result: list[str] = []
    for group in groups:
        for raw_line in group:
            line = raw_line.strip()
            if not line or line in seen:
                continue
            seen.add(line)
            result.append(line)
    return result


def configured_connection_workflow_line(*, audience: str = "this chat") -> str:
    """Shared guidance for chat-scoped default SQL connection handling."""
    return (
        "If `defaultCatalogConnectionId` appears in context, that connection is already "
        f"configured for {audience}; use it without asking for connection details first."
    )


def configured_connection_hard_stop_line(
    *,
    invalid_scope_clause: str = (
        "unless a tool explicitly reports that the configured scope is invalid or unavailable."
    ),
) -> str:
    """Shared hard stop for redundant connection questions."""
    return (
        "Do not ask for a connection ID, database name, or engine when the chat context "
        f"already provides `defaultCatalogConnectionId` {invalid_scope_clause}"
    )


def clarify_after_discovery_line() -> str:
    """Shared guidance for when clarification is actually warranted."""
    return "Ask a clarifying question only after discovery leaves genuine ambiguity."


def no_manual_workaround_line(
    *,
    task: str = "run SQL, export CSV, or stage intermediate files",
    capability: str = "the available tools can produce the needed result",
) -> str:
    """Shared guidance to avoid pushing tool-available work back to the user."""
    return f"Do not ask the user to manually {task} when {capability}."


def reusable_handoff_line() -> str:
    """Shared guidance for cross-agent handoff quality."""
    return "Pass reusable IDs and handles forward rather than pasting previews."


def delegated_specialist_line() -> str:
    """Frame a specialist as a delegated worker returning results to the coordinator."""
    return (
        "You receive a self-contained task from the coordinator and see only that task "
        "plus shared session state; return the result, artifact IDs, or the exact missing "
        "input in your final response."
    )


def verify_claims_line(*, subject: str = "platform limitations") -> str:
    """Shared guidance so reported limitations get verified before being used."""
    return (
        f"Do not claim {subject} unless a tool in this run returned that error; "
        "verify a reported limitation before relying on it."
    )


def catalog_discovery_line(*, has_catalog_search: bool) -> str:
    """Tool-driven schema discovery guidance based on available catalog capabilities."""
    if has_catalog_search:
        return (
            "Use `search_catalog`, `discover`, and `inspect_entities_columns` to find tables, "
            "curated knowledge, and schemas."
        )
    return (
        "Use `list_namespaces`, `list_entities`, and `inspect_entity_columns` to discover schemas."
    )


def knowledge_grounding_line() -> str:
    """Guidance on curated knowledge vs catalog schema, and its trust signals."""
    return (
        "Catalog tools give schema facts; curated knowledge gives definitions, metrics, and join "
        "rules. Prefer reviewed concepts, cite concept IDs, and save new definitions as drafts."
    )


def managed_python_environment_line() -> str:
    """State the pinned managed Python environment so agents report versions directly."""
    import_name_version = ", ".join(
        f"{DISTRIBUTION_TO_IMPORT_NAME.get(spec.split('==', 1)[0], spec.split('==', 1)[0])}"
        f" {spec.split('==', 1)[1]}"
        for spec in MANAGED_VENV_PACKAGES
    )
    optional_names = ", ".join(
        DISTRIBUTION_TO_IMPORT_NAME.get(spec.split("==", 1)[0], spec.split("==", 1)[0])
        for spec in OPTIONAL_VENV_PACKAGES
    )
    python_version = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    return (
        f"Managed environment: CPython {python_version} with {import_name_version}. "
        "These versions are authoritative — do not probe the host environment "
        "(e.g. `platform.platform()` reads blocked host files). "
        f"Optional packages ({optional_names}) are not importable until installed from "
        "Python Environment → Managed Packages. "
        "The sandbox allows only direct imports from the Supported libraries list and blocks "
        "`__import__`, `exec`, `eval`, `os`, `sys`, `pathlib`, `urllib`, and `importlib`."
    )


def catalog_reliability_line(*, has_catalog_search: bool) -> str:
    """Recovery guidance after failed discovery or SQL execution."""
    if has_catalog_search:
        return "If a query fails, re-check names and columns with `search_catalog` or `inspect_entity_columns`."
    return "If a query fails, re-check names and columns with `list_entities` or `inspect_entity_columns`."


def complex_analysis_routing_line() -> str:
    """Shared guidance for notebook-first routing of ML and complex analysis."""
    return (
        "Route ML, statistical modeling, and multi-step dependent analysis to Notebook Agent; "
        "simple lookups stay with SQL Agent."
    )


def inline_fast_path_line() -> str:
    """Shared guidance to keep simple requests on the fast inline path."""
    return "Keep simple requests fast: one lookup is SQL; one aggregated chart is SQL + Chart."


def batch_tool_calls_line() -> str:
    """Shared guidance to cut model round trips by batching independent tool calls."""
    return (
        "Batch independent tool calls into the same assistant turn when their arguments do not "
        "depend on each other (for example, add several notebook blocks before executing them); "
        "each extra round trip re-sends the whole conversation. Never batch external-execution "
        "tools that persist shared artifact state."
    )


def notebook_scope_line() -> str:
    """Keep notebook deliverables sized to the request rather than over-built."""
    return (
        "Use Notebook Agent for notebook or report requests and genuinely multi-step work. "
        "A data-and-chart notebook needs no Python blocks; add Python only when analysis requires it."
    )


def _format_section(title: str, lines: list[str]) -> str:
    body = "\n".join(f"- {line}" for line in dedupe_lines(lines))
    return f"**{title}**:\n{body}"


def build_role_instructions(
    *,
    intro: str,
    context_summary: str,
    attached_data_summary: str | None = None,
    owned_actions: list[str],
    workflow: list[str],
    hard_stops: list[str],
    response_contract: list[str] | None = None,
) -> str:
    """Build a compact instruction set with consistent sections."""

    sections = [
        intro.strip(),
        f"**Context**:\n{context_summary}",
    ]
    if attached_data_summary:
        sections.append(f"**Attached Data**:\n{attached_data_summary}")
    sections.extend(
        [
            _format_section("Owned Actions", dedupe_lines(owned_actions)),
            _format_section("Workflow", dedupe_lines(workflow)),
            _format_section("Hard Stops", dedupe_lines(hard_stops)),
        ]
    )
    if response_contract:
        sections.append(_format_section("Response Contract", dedupe_lines(response_contract)))
    return dedent("\n\n".join(sections)).strip()
