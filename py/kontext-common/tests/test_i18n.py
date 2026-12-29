"""Tests for the backend message catalog and locale negotiation."""

from __future__ import annotations

import re

from kontext.common.i18n import (
    DEFAULT_LOCALE,
    localize_message,
    localize_title,
    match_locale,
    negotiate_locale,
    normalize_locale,
)
from kontext.common.i18n.locales import en, zh_cn

_PLACEHOLDER = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")


def test_match_locale_maps_supported_variants() -> None:
    assert match_locale("zh") == "zh-CN"
    assert match_locale("zh-CN") == "zh-CN"
    assert match_locale("zh_cn") == "zh-CN"
    assert match_locale("zh-Hans") == "zh-CN"
    assert match_locale("zh-TW") == "zh-CN"
    assert match_locale("en-US") == "en"
    assert match_locale("fr-FR") is None
    assert match_locale(None) is None


def test_normalize_locale_falls_back_to_default() -> None:
    assert normalize_locale("zh-CN") == "zh-CN"
    assert normalize_locale("zh") == "zh-CN"
    assert normalize_locale("fr") == DEFAULT_LOCALE
    assert normalize_locale(None) == DEFAULT_LOCALE


def test_negotiate_locale_honours_quality_values() -> None:
    assert negotiate_locale(None) == DEFAULT_LOCALE
    assert negotiate_locale("zh-CN,zh;q=0.9,en;q=0.8") == "zh-CN"
    assert negotiate_locale("en-US,zh;q=0.5") == "en"
    assert negotiate_locale("fr-FR,zh;q=0.8,en;q=0.7") == "zh-CN"
    assert negotiate_locale("zh;q=0,en;q=0.5") == "en"
    assert negotiate_locale("fr-FR") == DEFAULT_LOCALE


def test_localize_message_exact_template_and_fallback() -> None:
    assert localize_message("Chat session not found", "zh-CN") == "未找到对话会话"
    assert localize_message("File abc-123 not found", "zh-CN") == "未找到文件 abc-123"
    assert (
        localize_message("Path '/tmp/secret.db' does not exist.", "zh-CN")
        == "路径“/tmp/secret.db”不存在。"
    )
    # Unknown messages and the default locale pass through untouched.
    assert localize_message("Something custom", "zh-CN") == "Something custom"
    assert localize_message("Chat session not found", "en") == "Chat session not found"
    assert localize_message("", "zh-CN") == ""


def test_localize_title() -> None:
    assert localize_title("Not Found", "zh-CN") == "未找到"
    assert localize_title("Path Access Denied", "zh-CN") == "路径访问被拒绝"
    assert localize_title("Not Found", "en") == "Not Found"
    assert localize_title("Custom Title", "zh-CN") == "Custom Title"


def test_catalogs_keep_titles_and_messages_aligned() -> None:
    assert set(zh_cn.TITLES) == set(en.TITLES)
    assert set(zh_cn.MESSAGES) == set(en.MESSAGES)

    for source, translated in zh_cn.MESSAGES.items():
        assert translated.strip()
        assert sorted(_PLACEHOLDER.findall(translated)) == sorted(_PLACEHOLDER.findall(source))
