"""Tests for the OKF freshness/trust gate."""

from __future__ import annotations

from datetime import UTC, date, datetime

from kontext.okf import (
    concept_trust_tier,
    is_concept_fresh,
    trust_tier,
)


class TestTrustGate:
    def test_concept_without_trust_fields_is_fresh(self) -> None:
        assert is_concept_fresh({}) is True

    def test_draft_status_is_not_fresh(self) -> None:
        # OKF lifecycle value.
        assert is_concept_fresh({"status": "draft"}) is False

    def test_legacy_alias_statuses_are_normalized(self) -> None:
        # Kontext's historical aliases map onto the OKF vocabulary on read.
        assert is_concept_fresh({"status": "active"}) is True
        assert is_concept_fresh({"status": "proposed"}) is False
        assert is_concept_fresh({"status": "retired"}) is False

    def test_stable_status_is_fresh(self) -> None:
        assert is_concept_fresh({"status": "stable"}) is True

    def test_expired_iso_datetime_stale_after_is_not_fresh(self) -> None:
        # OKF v0.2 emits full ISO datetimes with an offset.
        assert (
            is_concept_fresh(
                {"stale_after": "2020-01-01T00:00:00Z"},
                now=date(2026, 1, 1),
            )
            is False
        )

    def test_legacy_date_only_stale_after_still_parses(self) -> None:
        assert (
            is_concept_fresh(
                {"stale_after": "2020-01-01"},
                now=date(2026, 1, 1),
            )
            is False
        )

    def test_future_stale_after_is_fresh(self) -> None:
        assert (
            is_concept_fresh(
                {"stale_after": "2030-01-01T00:00:00+00:00"},
                now=date(2026, 1, 1),
            )
            is True
        )


class TestFreshnessV03:
    def test_unknown_status_is_not_fresh(self) -> None:
        # OKF v0.3 §5.4: an unknown status is not `stable`.
        assert is_concept_fresh({"status": "stabe"}) is False

    def test_absent_status_is_fresh(self) -> None:
        assert is_concept_fresh({}) is True

    def test_malformed_stale_after_is_not_fresh(self) -> None:
        # OKF v0.3 §5.5/§11.2: never treat an unparseable stale_after as fresh.
        assert is_concept_fresh({"stale_after": "soon-ish"}) is False

    def test_stale_boundary_is_stale(self) -> None:
        # Stale when now >= stale_after.
        assert (
            is_concept_fresh(
                {"stale_after": "2026-12-31T00:00:00Z"},
                now=datetime(2026, 12, 31, 0, 0, tzinfo=UTC),
            )
            is False
        )
        assert (
            is_concept_fresh(
                {"stale_after": "2026-12-31T00:00:00Z"},
                now=datetime(2026, 12, 30, 23, 59, 59, tzinfo=UTC),
            )
            is True
        )


class TestTrustTier:
    def _metadata(self, generated_at: str | None, events: list[dict]) -> dict:
        return {"generated_at": generated_at, "verified_events": events}

    def test_no_events_is_unverified(self) -> None:
        assert trust_tier(self._metadata("2026-01-01T00:00:00Z", [])) == "unverified"

    def test_non_human_event_does_not_raise_tier(self) -> None:
        meta = self._metadata(
            "2026-01-01T00:00:00Z",
            [{"by": "process:ci", "at": "2026-01-02T00:00:00Z"}],
        )
        assert trust_tier(meta) == "unverified"

    def test_current_human_event_is_human_reviewed(self) -> None:
        meta = self._metadata(
            "2026-01-01T00:00:00Z",
            [{"by": "human:alice", "at": "2026-01-02T00:00:00Z"}],
        )
        assert trust_tier(meta) == "human-reviewed"

    def test_human_event_before_last_content_change_is_not_current(self) -> None:
        # An agent rewrote the concept after the human reviewed it.
        meta = self._metadata(
            "2026-02-01T00:00:00Z",
            [{"by": "human:alice", "at": "2026-01-02T00:00:00Z"}],
        )
        assert trust_tier(meta) == "unverified"

    def test_event_without_at_is_ignored(self) -> None:
        meta = self._metadata(
            "2026-01-01T00:00:00Z",
            [{"by": "human:alice", "at": None}],
        )
        assert trust_tier(meta) == "unverified"

    def test_team_actor_is_not_human(self) -> None:
        meta = self._metadata(
            None,
            [{"by": "team:finance-fpa", "at": "2026-01-02T00:00:00Z"}],
        )
        assert trust_tier(meta) == "unverified"

    def test_concept_trust_tier_matches_metadata(self) -> None:
        from kontext.okf import OkfAttestation, OkfConcept, OkfProvenanceActor

        concept = OkfConcept(
            id="metrics/revenue",
            type="Metric",
            attestation=OkfAttestation(
                generated=OkfProvenanceActor(by="human:alice", at=datetime(2026, 1, 1, tzinfo=UTC)),
                verified=[OkfProvenanceActor(by="human:bob", at=datetime(2026, 1, 2, tzinfo=UTC))],
            ),
        )
        assert concept_trust_tier(concept) == "human-reviewed"
