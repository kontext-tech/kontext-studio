"""Locale negotiation and message localization for API responses.

English source messages double as catalog keys (gettext-style), so existing
``raise HTTPException(detail="...")`` and ``KontextError(...)`` call sites
gain translations without carrying locale state. Unknown messages pass through
unchanged.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import cache

from .locales import LOCALES, SUPPORTED_LOCALES

DEFAULT_LOCALE = "en"

_PLACEHOLDER_PATTERN = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")


def match_locale(tag: str | None) -> str | None:
    """Map a BCP 47 tag to a supported backend locale code."""
    if not tag:
        return None

    normalized = tag.strip().lower().replace("_", "-")
    if not normalized:
        return None

    # All Chinese variants currently map to Simplified Chinese: it is the only
    # Chinese catalog we ship, and English would be worse for zh-TW/zh-HK users.
    if normalized == "zh" or normalized.startswith("zh-"):
        return "zh-CN"
    if normalized == "en" or normalized.startswith("en-"):
        return "en"
    return None


def normalize_locale(value: str | None) -> str:
    if value in SUPPORTED_LOCALES:
        return str(value)
    return match_locale(value) or DEFAULT_LOCALE


def negotiate_locale(accept_language: str | None) -> str:
    """Pick the best supported locale from an ``Accept-Language`` header."""
    if not accept_language:
        return DEFAULT_LOCALE

    candidates: list[tuple[float, int, str]] = []
    for index, part in enumerate(accept_language.split(",")):
        segments = part.strip().split(";")
        tag = segments[0].strip()
        if not tag:
            continue

        quality = 1.0
        for parameter in segments[1:]:
            parameter = parameter.strip()
            if parameter.startswith("q="):
                try:
                    quality = float(parameter[2:])
                except ValueError:
                    quality = 0.0

        locale = match_locale(tag)
        if locale is not None and quality > 0:
            candidates.append((quality, index, locale))

    if not candidates:
        return DEFAULT_LOCALE

    candidates.sort(key=lambda item: (-item[0], item[1]))
    return candidates[0][2]


@dataclass(frozen=True)
class _Template:
    regex: re.Pattern[str]
    translated: str


@cache
def _compiled_catalog(locale: str) -> tuple[dict[str, str], tuple[_Template, ...]]:
    data = LOCALES.get(locale)
    if data is None:
        return {}, ()

    messages = data["messages"]
    exact: dict[str, str] = {}
    templates: list[_Template] = []

    for source, translated in messages.items():
        placeholders = list(_PLACEHOLDER_PATTERN.finditer(source))
        if not placeholders:
            exact[source] = translated
            continue

        parts: list[str] = []
        last_end = 0
        for placeholder in placeholders:
            parts.append(re.escape(source[last_end : placeholder.start()]))
            parts.append(f"(?P<{placeholder.group(1)}>.+?)")
            last_end = placeholder.end()
        parts.append(re.escape(source[last_end:]))
        templates.append(
            _Template(
                regex=re.compile("^" + "".join(parts) + "$"),
                translated=translated,
            )
        )

    # Match longer/more specific templates first.
    templates.sort(key=lambda template: len(template.regex.pattern), reverse=True)
    return exact, tuple(templates)


def localize_message(message: str, locale: str | None = None) -> str:
    """Translate an English API message into ``locale`` when a match exists."""
    if not message:
        return message

    resolved = normalize_locale(locale)
    if resolved == DEFAULT_LOCALE:
        return message

    exact, templates = _compiled_catalog(resolved)
    translated = exact.get(message)
    if translated is not None:
        return translated

    for template in templates:
        match = template.regex.match(message)
        if match is not None:
            return template.translated.format_map(match.groupdict())

    return message


def localize_title(title: str, locale: str | None = None) -> str:
    """Translate a standard problem-details title into ``locale``."""
    resolved = normalize_locale(locale)
    if resolved == DEFAULT_LOCALE or not title:
        return title

    data = LOCALES.get(resolved)
    if data is not None:
        translated = data["titles"].get(title)
        if translated is not None:
            return translated

    return localize_message(title, resolved)
