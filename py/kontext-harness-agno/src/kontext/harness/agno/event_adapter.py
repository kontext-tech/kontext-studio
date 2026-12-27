"""Agno-specific event adapter constants used by the framework-neutral converter."""

from __future__ import annotations

from agno.agent import (
    ReasoningCompletedEvent,
    ReasoningStartedEvent,
    ReasoningStepEvent,
    RunCancelledEvent,
    RunCompletedEvent,
    RunContentEvent,
    RunErrorEvent,
    RunOutputEvent,
    RunPausedEvent,
    RunStartedEvent,
    ToolCallCompletedEvent,
    ToolCallStartedEvent,
)
from agno.run.agent import (
    IntermediateRunContentEvent,
    ModelRequestCompletedEvent,
    ModelRequestStartedEvent,
    ReasoningContentDeltaEvent,
    RunContentCompletedEvent,
    RunOutput,
    ToolCallErrorEvent,
)
from agno.run.agent import RunContentEvent as AgentRunContentEvent

AgnoEvent = (
    RunOutputEvent
    | RunStartedEvent
    | RunContentEvent
    | RunCompletedEvent
    | RunErrorEvent
    | RunPausedEvent
    | ToolCallStartedEvent
    | ToolCallCompletedEvent
    | ToolCallErrorEvent
    | ReasoningStartedEvent
    | ReasoningStepEvent
    | ReasoningCompletedEvent
    | ReasoningContentDeltaEvent
    | RunContentCompletedEvent
    | IntermediateRunContentEvent
    | ModelRequestStartedEvent
    | ModelRequestCompletedEvent
)

RUN_OUTPUT_EVENTS = (RunOutput,)
RUN_STARTED_EVENTS = (RunStartedEvent,)
RUN_CONTENT_EVENTS = (RunContentEvent, AgentRunContentEvent)
RUN_COMPLETED_EVENTS = (RunCompletedEvent,)
RUN_ERROR_EVENTS = (RunErrorEvent,)
RUN_CANCELLED_EVENTS = (RunCancelledEvent,)
RUN_PAUSED_EVENTS = (RunPausedEvent,)
TOOL_CALL_STARTED_EVENTS = (ToolCallStartedEvent,)
TOOL_CALL_COMPLETED_EVENTS = (ToolCallCompletedEvent,)
TOOL_CALL_ERROR_EVENTS = (ToolCallErrorEvent,)
REASONING_EVENTS = (
    ReasoningStartedEvent,
    ReasoningStepEvent,
    ReasoningCompletedEvent,
    ReasoningContentDeltaEvent,
)
REASONING_CONTENT_DELTA_EVENTS = (ReasoningContentDeltaEvent,)
REASONING_STEP_EVENTS = (ReasoningStepEvent,)
RUN_CONTENT_COMPLETED_EVENTS = (RunContentCompletedEvent,)
INTERMEDIATE_RUN_CONTENT_EVENTS = (IntermediateRunContentEvent,)
MODEL_REQUEST_STARTED_EVENTS = (ModelRequestStartedEvent,)
MODEL_REQUEST_COMPLETED_EVENTS = (ModelRequestCompletedEvent,)
