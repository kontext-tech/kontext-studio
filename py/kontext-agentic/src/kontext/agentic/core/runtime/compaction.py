"""Conversation compaction: folding thresholds and summary requests."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from kontext.common.contracts import ModelMessage, ModelRequest, TextPart

from .history import history_runs, last_user_message_index, render_transcript
from .state import StateMessage

__all__ = [
    "SUMMARY_SYSTEM_PROMPT",
    "CompactionPlan",
    "build_summary_request",
    "compaction_threshold",
    "plan_compaction",
]

SUMMARY_SYSTEM_PROMPT = (
    "You summarize earlier turns of an agent conversation so they can replace "
    "older messages in the model's context. Return a concise plain-text summary "
    "that preserves the user's goal, decisions, important numbers and IDs "
    "(artifact, notebook, table and tool-call identifiers), executed tool "
    "results, and any pending work. Do not add commentary or formatting rules "
    "beyond what helps the agent continue the task."
)


@dataclass(frozen=True)
class CompactionPlan:
    """How many leading messages to fold into the summary."""

    fold_until: int
    messages_to_fold: list[StateMessage]


def compaction_threshold(*, context_window: int | None, trigger_ratio: float) -> int | None:
    if not context_window or context_window <= 0:
        return None
    return max(1, int(context_window * trigger_ratio))


def _plan_current_run_fold(
    messages: Sequence[StateMessage],
    *,
    current_start: int,
    retain_turns: int,
    already_folded: int,
) -> int | None:
    """Return a fold boundary inside the active run when it grew too long.

    Groups are one assistant turn plus the tool messages answering its calls,
    so a fold boundary never splits a tool call from its result.
    """
    groups: list[int] = []
    index = current_start + 1
    while index < len(messages):
        if messages[index].message.role == "assistant":
            groups.append(index)
            index += 1
            while index < len(messages) and messages[index].message.role != "assistant":
                index += 1
        else:
            index += 1
    if not groups:
        return None

    keep = max(retain_turns, 0)
    if keep == 0:
        fold_until = len(messages)
    else:
        if len(groups) <= keep:
            return None
        fold_until = groups[-keep]
    if fold_until <= already_folded:
        return None
    return fold_until


def plan_compaction(
    messages: Sequence[StateMessage],
    *,
    retain_turns: int,
    already_folded: int = 0,
) -> CompactionPlan | None:
    """Fold earlier turns, keeping ``retain_turns`` verbatim.

    History runs before the current user message are folded first. When there
    is nothing new to fold there, a long single run folds its own older
    assistant/tool groups so autonomous tool loops cannot grow unbounded.
    """
    current_start = last_user_message_index(messages)
    if current_start < 0:
        return None
    history = list(messages[:current_start])
    runs = history_runs(history)
    keep = max(retain_turns, 0)
    retained_runs = runs[-keep:] if keep else []
    fold_until = len(history) - sum(len(run) for run in retained_runs)
    if fold_until <= already_folded:
        fold_until = _plan_current_run_fold(
            messages,
            current_start=current_start,
            retain_turns=retain_turns,
            already_folded=already_folded,
        )
        if fold_until is None:
            return None
    return CompactionPlan(
        fold_until=fold_until,
        messages_to_fold=list(messages[already_folded:fold_until]),
    )


def build_summary_request(
    messages_to_fold: Sequence[StateMessage], *, existing_summary: str | None = None
) -> ModelRequest:
    transcript = render_transcript(messages_to_fold)
    if existing_summary:
        transcript = f"Previous summary:\n{existing_summary}\n\nNew turns:\n{transcript}"
    return ModelRequest(
        system=SUMMARY_SYSTEM_PROMPT,
        messages=(
            ModelMessage(
                role="user",
                parts=(TextPart(text=f"Summarize these earlier turns:\n\n{transcript}"),),
            ),
        ),
    )
