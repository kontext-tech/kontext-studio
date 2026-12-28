"""Coordinator delegation helpers: member identity and the delegation tool."""

from __future__ import annotations

from dataclasses import dataclass

from kontext.agentic.core.spec import AgentSpec
from kontext.common.constants.tool_names import DELEGATE_TASK_TO_MEMBER_TOOL_NAME

from .tool_execution import ToolBinding

__all__ = [
    "DelegationMember",
    "build_delegation_binding",
    "build_members",
    "resolve_member",
]


@dataclass(frozen=True)
class DelegationMember:
    """A materialized member the coordinator may delegate to."""

    member_id: str
    name: str
    description: str
    spec: AgentSpec


def build_members(spec: AgentSpec, *, project_id: str) -> list[DelegationMember]:
    return [
        DelegationMember(
            member_id=f"{project_id}-{member.descriptor.id}",
            name=member.descriptor.name,
            description=member.descriptor.description,
            spec=member,
        )
        for member in spec.members
    ]


def resolve_member(
    members: list[DelegationMember], member_id: str | None
) -> DelegationMember | None:
    if not member_id:
        return None
    for member in members:
        if member_id in (member.member_id, member.name, str(member.spec.descriptor.id)):
            return member
    return None


def build_delegation_binding(members: list[DelegationMember]) -> ToolBinding:
    member_lines = "\n".join(
        f"- {member.member_id}: {member.name} — {member.description}" for member in members
    )
    description = (
        "Delegate a task to one specialist member agent and return its final response. "
        "Write a clear, self-contained task with any ids, columns, or handles the member "
        "needs.\n\n"
        f"Available members:\n{member_lines}"
    )
    parameters = {
        "type": "object",
        "properties": {
            "member_id": {
                "type": "string",
                "description": "Member identifier from the available members list.",
            },
            "task": {
                "type": "string",
                "description": "Self-contained task for the member.",
            },
        },
        "required": ["member_id", "task"],
    }
    return ToolBinding(
        name=DELEGATE_TASK_TO_MEMBER_TOOL_NAME,
        description=description,
        parameters=parameters,
        strict=False,
        callable=None,
    )
