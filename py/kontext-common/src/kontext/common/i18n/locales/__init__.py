"""Locale registry for backend messages.

To add a language: add a module with ``TITLES`` and ``MESSAGES`` dicts (copy
``en.py`` as the template), register it below, and add the code to the
frontend ``SUPPORTED_LOCALES`` list.
"""

from __future__ import annotations

from . import en, zh_cn

LOCALES: dict[str, dict[str, dict[str, str]]] = {
    "en": {"titles": en.TITLES, "messages": en.MESSAGES},
    "zh-CN": {"titles": zh_cn.TITLES, "messages": zh_cn.MESSAGES},
}

SUPPORTED_LOCALES: tuple[str, ...] = tuple(LOCALES)
