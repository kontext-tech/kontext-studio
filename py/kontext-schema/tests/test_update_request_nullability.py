from __future__ import annotations

from kontext.schema import (
    QuerySessionStatus,
    UpdateQuerySessionRequest,
)


def test_update_query_session_request_omits_none_values_from_payload():
    # Omitting optional non-nullable fields should produce an empty payload
    request = UpdateQuerySessionRequest()

    assert request.to_dict() == {}


def test_update_query_session_request_serializes_values_normally():
    request = UpdateQuerySessionRequest(status=QuerySessionStatus.CLOSED)

    assert request.to_dict() == {"status": QuerySessionStatus.CLOSED}
