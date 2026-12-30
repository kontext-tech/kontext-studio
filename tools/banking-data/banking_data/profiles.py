"""Generation profiles and frozen date window defaults."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

DEFAULT_AS_OF = date(2026, 11, 30)
DEFAULT_SEED = 20261130
GEOGRAPHY_EDITION = "ASGS_2026_ED4"


@dataclass(frozen=True)
class Profile:
    name: str
    customers: int
    accounts: int
    history_months: int
    as_of_date: date
    transaction_range: tuple[int, int]
    application_range: tuple[int, int]
    hardship_range: tuple[int, int]

    @property
    def history_start(self) -> date:
        total_months = self.as_of_date.year * 12 + (self.as_of_date.month - 1)
        start_index = total_months - (self.history_months - 1)
        year, month_index = divmod(start_index, 12)
        return date(year, month_index + 1, 1)


SMOKE = Profile(
    name="smoke",
    customers=300,
    accounts=450,
    history_months=12,
    as_of_date=DEFAULT_AS_OF,
    transaction_range=(25_000, 50_000),
    application_range=(40, 70),
    hardship_range=(8, 15),
)

STANDARD = Profile(
    name="standard",
    customers=25_000,
    accounts=40_000,
    history_months=60,
    as_of_date=DEFAULT_AS_OF,
    transaction_range=(12_000_000, 20_000_000),
    application_range=(4_500, 7_000),
    hardship_range=(350, 550),
)

PROFILES = {profile.name: profile for profile in (SMOKE, STANDARD)}


def get_profile(name: str) -> Profile:
    try:
        return PROFILES[name]
    except KeyError as exc:
        raise ValueError(f"unknown profile {name!r}; expected one of {sorted(PROFILES)}") from exc
