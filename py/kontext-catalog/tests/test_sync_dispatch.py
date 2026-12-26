from __future__ import annotations

from types import SimpleNamespace
from uuid import uuid4

import pytest

from kontext.catalog.sync_dispatch import CatalogSyncDispatchService
from kontext.common.jobs.trigger_actor import user_actor
from kontext.schema import (
    CatalogConnection,
    CatalogConnectionCapabilities,
    CatalogConnectionConfig,
    CatalogConnectionKind,
    CatalogSourceKind,
)


@pytest.mark.asyncio
async def test_queue_initial_sync_creates_job_run_and_marks_connection_queued(
    monkeypatch,
):
    project_id = "00000000-0000-0000-0000-000000000001"
    connection = CatalogConnection(
        id="00000000-0000-0000-0000-00000000000a",
        project_id=project_id,
        provider_kind=CatalogSourceKind.POSTGRESQLEXTERNAL,
        connection_kind=CatalogConnectionKind.EXTERNAL,
        display_name="Warehouse",
        config=CatalogConnectionConfig(
            host="localhost",
            database_name="postgres",
        ),
        capabilities=CatalogConnectionCapabilities(),
    )
    service = CatalogSyncDispatchService(project_id=project_id)
    recorded: dict[str, object] = {}
    call_order: list[str] = []

    async def fake_ensure_job_exists_async(self, **kwargs):
        recorded["job_type"] = kwargs["job_type"]
        return SimpleNamespace(id=uuid4(), name=kwargs["name"], timeout=300)

    async def fake_dispatch(**kwargs):
        call_order.append("dispatch")
        recorded["parameters"] = kwargs["parameters"]
        recorded["triggered_by"] = kwargs["triggered_by"]
        return SimpleNamespace(id=str(uuid4()))

    async def fake_update_sync_status_async(connection_id, **kwargs):
        call_order.append(f"status:{kwargs['status']}")
        recorded["queued_connection_id"] = connection_id
        recorded["queued_status"] = kwargs["status"]
        return SimpleNamespace(status=kwargs["status"])

    monkeypatch.setattr(
        "kontext.catalog.sync_dispatch.JobService.ensure_job_exists_async",
        fake_ensure_job_exists_async,
    )
    monkeypatch.setattr(
        "kontext.catalog.sync_dispatch.create_queued_job_run",
        fake_dispatch,
    )
    monkeypatch.setattr(
        service._catalog_data_service,
        "update_sync_status_async",
        fake_update_sync_status_async,
    )

    queued = await service.queue_initial_sync(connection, triggered_by=user_actor("test"))

    assert queued is True
    assert recorded["job_type"] == "python.jobs.ExternalCatalogInitialSyncJob"
    assert recorded["parameters"] == {"connection_id": connection.id}
    assert recorded["queued_connection_id"] == connection.id
    assert recorded["queued_status"] == "queued"
    assert call_order == ["status:queued", "dispatch"]
