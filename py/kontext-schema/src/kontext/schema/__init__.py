"""Kontext schema models generated from the shared Zod contract.

Generated modules live in :mod:`kontext.schema._generated` and are rewritten by
``pnpm run generate:models``. This module and :mod:`kontext.schema.base` are
hand-written and survive regeneration.
"""

from ._generated import *  # noqa: F403
from ._generated import __all__ as _generated_all
from .base import SchemaModel
from .legacy_events import LEGACY_RUN_EVENT_NAMES, parse_run_event_json

__all__ = [  # pyright: ignore[reportUnsupportedDunderAll]
    *_generated_all,
    "LEGACY_RUN_EVENT_NAMES",
    "SchemaModel",
    "parse_run_event_json",
]
