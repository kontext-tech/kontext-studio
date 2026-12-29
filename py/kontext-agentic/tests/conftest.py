"""
Shared test fixtures and configuration for kontext-agentic tests.
"""

from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.fixture
def mock_query_session_service():
    """Create a mock query session service for testing."""

    class MockResult:
        def __init__(self):
            self.success = True
            self.error_message = None
            mock_col = MagicMock()
            mock_col.name = "placeholder"
            mock_col.type = "string"
            self.columns = [mock_col]
            self.rows = [["data"]]
            self.row_count = 1
            self.execution_time_ms = 10
            self.data_id = None

    class MockResponse:
        def __init__(self):
            self.success = True
            self.error_message = None
            self.total_execution_time_ms = 10
            self.result = MockResult()
            self.data_id = None

    mock_response = MockResponse()
    query_session_service = MagicMock()
    query_session_service.execute_sql = AsyncMock(return_value=mock_response)
    query_session_service.execute_sql_with_session_management = AsyncMock(
        return_value=mock_response
    )
    query_session_service.get_or_create_session = AsyncMock(
        return_value="550e8400-e29b-41d4-a716-446655440000"
    )
    return query_session_service


@pytest.fixture
def mock_service_provider(mock_query_session_service):
    """Create a mock service provider for testing."""
    provider = MagicMock()
    provider.get_query_session_service.return_value = mock_query_session_service
    provider.get_catalog_service.return_value = MagicMock()
    provider.get_catalog_index_service.return_value = AsyncMock()
    file_service = MagicMock()
    file_service.exists_by_id = AsyncMock(return_value=False)
    file_service.get_file_content = AsyncMock()

    file_service.materialize_inline_data = AsyncMock(
        return_value="2eb96811-39fe-47a4-7e25-08de0be1d151"
    )
    file_service.get_data_table_file = AsyncMock()
    file_service.get_inline_data_rows = AsyncMock()
    provider.get_file_service.return_value = file_service
    provider.get_project_service.return_value = MagicMock()
    provider.get_chat_session_service.return_value = None
    return provider


@pytest.fixture
def sample_project():
    """Create a sample ProjectModel for testing."""
    from kontext.schema import ProjectModel

    # Use model_construct to bypass validation for testing
    return ProjectModel.model_construct(
        id="1eb96811-39fe-47a4-7e25-08de0be1d149",
        project_code="test-project",
        project_name="Test Project",
        project_description="A test project",
        access_level="Private",
        configuration={},
        owner_id="1eb96811-39fe-47a4-7e25-08de0be1d150",
    )
