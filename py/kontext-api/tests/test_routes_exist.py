import os
import sys

# Ensure src is on the path for test discovery
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from kontext.api.main import app  # type: ignore
from kontext.api.testing import iter_effective_api_routes  # type: ignore


def _get_paths() -> set[str]:
    return {route.path for route in iter_effective_api_routes(app)}


def test_expected_routes_are_registered():
    paths = _get_paths()
    # This API is mounted at the root (no global /api prefix). See
    # kontext.api.main:create_app() for router mounting.
    api_prefix = ""
    # Health
    assert f"{api_prefix}/ping" in paths
    assert f"{api_prefix}/health" in paths
    # Data (query)
    assert f"{api_prefix}/query/execute" in paths
    assert f"{api_prefix}/session/init" in paths
    assert f"{api_prefix}/runs" in paths
    assert f"{api_prefix}/runs/{{runId}}" in paths
    assert f"{api_prefix}/runs/{{runId}}/input" in paths
    assert f"{api_prefix}/runs/{{runId}}/cancel" in paths
    # AI
    assert f"{api_prefix}/ai/chat/stream" in paths
    assert f"{api_prefix}/ai/chat/upload-preparations" in paths
    assert f"{api_prefix}/ai/chat/upload-preparations/{{runId}}" in paths
    assert f"{api_prefix}/ai/chat/session/{{chatSessionId}}/attachment-context" in paths
