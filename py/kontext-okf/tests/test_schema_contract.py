"""Contract tests for the OKF model surface."""

import pytest
from pydantic import ValidationError

from kontext.okf import OkfAttestation, OkfConcept, OkfSource


def test_date_like_fields_require_valid_iso_dates() -> None:
    with pytest.raises(ValidationError):
        OkfConcept(
            id="tables/orders",
            type="table",
            title="Orders",
            attestation=OkfAttestation(
                stale_after="not-a-date",  # type: ignore[arg-type]
                sources=[
                    OkfSource(
                        id="ref-1",
                        resource="https://example.test/orders",
                    )
                ],
            ),
        )
