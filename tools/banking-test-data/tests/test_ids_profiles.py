from __future__ import annotations

from datetime import date

import pytest
from banking_test_data.ids import BANKING_NAMESPACE, entity_uuid, make_id, stable_uuid
from banking_test_data.profiles import PROFILES, get_profile


def test_ids_are_stable_and_padded() -> None:
    assert make_id("ACCT", 1) == "ACCT-000001"
    assert make_id("ACCT", 1234567) == "ACCT-1234567"
    assert entity_uuid("account", 1) == entity_uuid("account", 1)
    assert entity_uuid("account", 1) != entity_uuid("party", 1)
    assert stable_uuid(BANKING_NAMESPACE, "a") == stable_uuid(BANKING_NAMESPACE, "a")
    with pytest.raises(ValueError):
        make_id("ACCT", 0)


def test_profiles_and_history_windows() -> None:
    assert set(PROFILES) == {"smoke", "standard"}
    smoke = get_profile("smoke")
    standard = get_profile("standard")
    assert smoke.customers == 300
    assert standard.customers == 25_000
    assert smoke.history_months == 12
    assert standard.history_months == 60
    assert smoke.as_of_date == date(2026, 11, 30)
    assert smoke.history_start == date(2025, 12, 1)
    assert standard.history_start == date(2021, 12, 1)
    with pytest.raises(ValueError):
        get_profile("large")
