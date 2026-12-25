"""Tests for the OKF v0.3 concept, export, and import endpoints."""

from __future__ import annotations

import io
import tarfile
import uuid
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from kontext.api.dependencies import AuthContext
from kontext.api.main import app
from kontext.api.routers.okf import CATALOG_READ_AUTH, CATALOG_WRITE_AUTH
from kontext.okf import OkfConcept, OkfConceptStore
from kontext.schema import (
    AccessLevel,
    ProjectConfiguration,
    ProjectModel,
    UserType,
    UserWithRolesModel,
)


@pytest.fixture(autouse=True)
def _clear_overrides():
    """Ensure FastAPI dependency overrides never leak between tests."""
    yield
    app.dependency_overrides.clear()


def _mock_auth(project_id: str) -> AuthContext:
    user_id = str(uuid.uuid4())
    project = ProjectModel(
        access_level=AccessLevel("Private"),
        date_created=datetime.now(UTC),
        id=project_id,
        project_name="Test Project",
        project_code="TEST",
        owner_id=str(uuid.uuid4()),
        is_deleted=False,
        configuration=ProjectConfiguration(
            allowed_file_types=[],
            features=[],
        ),
    )
    user = UserWithRolesModel(
        id=user_id,
        first_name="Test",
        last_name="User",
        user_type=UserType.USER,
        roles=[],
        permission_claims=[],
        project_roles={},
    )
    return AuthContext(project=project, user=user)


def test_export_returns_tar_gz_with_concept_markdown(monkeypatch, tmp_path):
    project_id = str(uuid.uuid4())
    store = OkfConceptStore(tmp_path / "okf")
    store.upsert_concepts(
        [
            OkfConcept(
                id="metrics/revenue",
                type="Metric",
                title="Revenue definition",
                description="Recognized revenue.",
                status="stable",
            ),
            OkfConcept(
                id="glossary/wau",
                type="Reference",
                title="WAU",
                description="Weekly active users.",
            ),
        ]
    )
    monkeypatch.setattr(
        "kontext.api.routers.okf.OkfConceptStore.for_project",
        lambda project_id: store,
    )
    app.dependency_overrides[CATALOG_READ_AUTH.dependency] = lambda: _mock_auth(project_id)

    client = TestClient(app)
    response = client.get("/catalog/okf/export", params={"projectId": project_id})

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/gzip"
    assert "attachment" in response.headers["content-disposition"]

    # The body is a tar.gz; extract and confirm it contains the concept files
    # plus generated index.md files (OKF §8).
    buf = io.BytesIO(response.content)
    with tarfile.open(fileobj=buf, mode="r:gz") as tar:
        names = tar.getnames()
        concept_files = [n for n in names if n.endswith(".md") and not n.endswith("index.md")]
        assert len(concept_files) == 2, names
        assert any(n.endswith("bundle/index.md") for n in names), names
        # The root index declares the targeted OKF version (§12).
        index_member = next(n for n in names if n.endswith("bundle/index.md"))
        index_file = tar.extractfile(index_member)
        assert index_file is not None
        index_text = index_file.read().decode("utf-8")
        assert 'okf_version: "0.3"' in index_text


def test_import_validates_bundle_and_reports_concept_count(monkeypatch, tmp_path):
    project_id = str(uuid.uuid4())
    store = OkfConceptStore(tmp_path / "okf")
    # Build a minimal valid bundle: one concept markdown file.
    concept_md = "---\nid: glossary/test\ntype: Reference\ntitle: Test concept\n---\nBody text.\n"
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        info = tarfile.TarInfo(name="bundle/glossary/test.md")
        data = concept_md.encode("utf-8")
        info.size = len(data)
        tar.addfile(info, io.BytesIO(data))
    buf.seek(0)

    monkeypatch.setattr(
        "kontext.api.routers.okf.OkfConceptStore.for_project",
        lambda project_id: store,
    )
    app.dependency_overrides[CATALOG_WRITE_AUTH.dependency] = lambda: _mock_auth(project_id)

    client = TestClient(app)
    response = client.post(
        "/catalog/okf/import",
        params={"projectId": project_id},
        files={"file": ("okf.tar.gz", buf, "application/gzip")},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["projectId"] == project_id
    assert body["importedConceptCount"] == 1
    assert body["conceptIds"] == ["glossary/test"]
    assert body["conformanceWarnings"] == []
    assert store.get_concept("glossary/test") is not None


def test_import_surfaces_conformance_warnings(monkeypatch, tmp_path):
    """A structurally off bundle imports but reports §11 rule-3 warnings."""
    project_id = str(uuid.uuid4())
    store = OkfConceptStore(tmp_path / "okf")
    concept_md = "---\ntype: Reference\ntitle: Test\n---\nBody.\n"
    bad_log = "# Log\n\n## June 1\n* init\n"
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for name, content in [
            ("bundle/glossary/test.md", concept_md),
            ("bundle/log.md", bad_log),
        ]:
            info = tarfile.TarInfo(name=name)
            data = content.encode("utf-8")
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    buf.seek(0)

    monkeypatch.setattr(
        "kontext.api.routers.okf.OkfConceptStore.for_project",
        lambda project_id: store,
    )
    app.dependency_overrides[CATALOG_WRITE_AUTH.dependency] = lambda: _mock_auth(project_id)

    client = TestClient(app)
    response = client.post(
        "/catalog/okf/import",
        params={"projectId": project_id},
        files={"file": ("okf.tar.gz", buf, "application/gzip")},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["importedConceptCount"] == 1
    assert any("log.md" in warning for warning in body["conformanceWarnings"])


def test_import_rejects_non_tar_gz(monkeypatch, tmp_path):
    project_id = str(uuid.uuid4())
    store = OkfConceptStore(tmp_path / "okf")
    monkeypatch.setattr(
        "kontext.api.routers.okf.OkfConceptStore.for_project",
        lambda project_id: store,
    )
    app.dependency_overrides[CATALOG_WRITE_AUTH.dependency] = lambda: _mock_auth(project_id)

    client = TestClient(app)
    response = client.post(
        "/catalog/okf/import",
        params={"projectId": project_id},
        files={"file": ("not-a-zip.txt", b"hello", "text/plain")},
    )
    assert response.status_code == 400


class _FakeKnowledgeService:
    """In-memory knowledge service double for routing tests."""

    def __init__(self, concepts):
        self._concepts = {c.id: c for c in concepts}
        self.warnings: list[str] = []

    async def list_concepts(self):
        return list(self._concepts.values())

    async def list_concepts_with_warnings(self):
        return list(self._concepts.values()), list(self.warnings)

    async def search_concepts(self, query, limit=10):
        return [c for c in self._concepts.values() if query.lower() in (c.title or "").lower()][
            :limit
        ]

    async def search_concepts_with_report(self, query, limit=10):
        from kontext.common.protocols import KnowledgeSearchReport

        matches = await self.search_concepts(query, limit=limit)
        return KnowledgeSearchReport(concepts=matches)

    async def save_agent_concept(self, *, concept, agent, chat_session_id=None):
        saved = concept.model_copy(update={"id": concept.id or "concepts/draft"})
        self._concepts[saved.id] = saved
        return saved

    async def get_concept(self, concept_id):
        return self._concepts.get(concept_id)

    async def upsert_concept(self, concept):
        self._concepts[concept.id] = concept
        return concept

    async def upsert_concepts(self, concepts):
        for concept in concepts:
            self._concepts[concept.id] = concept
        return len(concepts)

    async def delete_concept(self, concept_id):
        return self._concepts.pop(concept_id, None) is not None


def _patch_knowledge_service(monkeypatch, concepts):
    fake = _FakeKnowledgeService(concepts)

    async def _fake_service(auth_context):
        return fake

    monkeypatch.setattr("kontext.api.routers.okf._service", _fake_service)
    return fake


def test_list_and_search_concepts(monkeypatch):
    project_id = str(uuid.uuid4())
    _patch_knowledge_service(
        monkeypatch,
        [
            OkfConcept(id="metrics/revenue", type="Metric", title="Revenue definition"),
            OkfConcept(id="glossary/wau", type="Reference", title="Weekly Active Users"),
        ],
    )
    app.dependency_overrides[CATALOG_READ_AUTH.dependency] = lambda: _mock_auth(project_id)
    client = TestClient(app)

    listed = client.get("/catalog/okf/concepts", params={"projectId": project_id})
    assert listed.status_code == 200
    assert {c["id"] for c in listed.json()} == {"metrics/revenue", "glossary/wau"}

    searched = client.get(
        "/catalog/okf/concepts/search",
        params={"projectId": project_id, "query": "weekly"},
    )
    assert searched.status_code == 200
    assert [c["id"] for c in searched.json()] == ["glossary/wau"]


def test_get_unknown_concept_returns_404(monkeypatch):
    project_id = str(uuid.uuid4())
    _patch_knowledge_service(monkeypatch, [])
    app.dependency_overrides[CATALOG_READ_AUTH.dependency] = lambda: _mock_auth(project_id)
    client = TestClient(app)

    response = client.get(
        "/catalog/okf/concepts/missing/concept",
        params={"projectId": project_id},
    )
    assert response.status_code == 404


class TestUpsertProvenance:
    def test_upsert_stamps_human_provenance_and_ignores_client_verified(self, monkeypatch):
        project_id = str(uuid.uuid4())
        _patch_knowledge_service(monkeypatch, [])
        app.dependency_overrides[CATALOG_WRITE_AUTH.dependency] = lambda: _mock_auth(project_id)
        client = TestClient(app)

        response = client.put(
            "/catalog/okf/concepts/metrics/revenue",
            params={"projectId": project_id},
            json={
                "type": "Metric",
                "title": "Revenue",
                "body": "Sum of amount.",
                "attestation": {
                    "generated": {"by": "human:attacker", "at": "2020-01-01T00:00:00Z"},
                    "verified": [{"by": "human:attacker", "at": "2020-01-01T00:00:00Z"}],
                },
            },
        )
        assert response.status_code == 200, response.text
        body = response.json()
        generated = body["attestation"]["generated"]
        assert generated["by"].startswith("human:")
        assert generated["by"] != "human:attacker"
        # Client-sent verified events are discarded for a new concept.
        assert body["attestation"]["verified"] == []

    def test_content_edit_refreshes_generated_but_keeps_verified_history(self, monkeypatch):
        project_id = str(uuid.uuid4())
        from datetime import UTC, datetime

        from kontext.okf import OkfAttestation, OkfProvenanceActor

        existing = OkfConcept(
            id="metrics/revenue",
            type="Metric",
            title="Revenue",
            body="Old.",
            status="stable",
            attestation=OkfAttestation(
                generated=OkfProvenanceActor(by="human:alice", at=datetime(2026, 1, 1, tzinfo=UTC)),
                verified=[
                    OkfProvenanceActor(by="human:alice", at=datetime(2026, 1, 2, tzinfo=UTC))
                ],
            ),
        )
        _patch_knowledge_service(monkeypatch, [existing])
        app.dependency_overrides[CATALOG_WRITE_AUTH.dependency] = lambda: _mock_auth(project_id)
        client = TestClient(app)

        response = client.put(
            "/catalog/okf/concepts/metrics/revenue",
            params={"projectId": project_id},
            json={"type": "Metric", "title": "Revenue", "body": "New.", "status": "stable"},
        )
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["attestation"]["generated"]["at"] > "2026-01-01"
        assert len(body["attestation"]["verified"]) == 1
        assert body["attestation"]["verified"][0]["by"] == "human:alice"

    def test_invalid_concept_id_is_rejected(self, monkeypatch):
        project_id = str(uuid.uuid4())
        _patch_knowledge_service(monkeypatch, [])
        app.dependency_overrides[CATALOG_WRITE_AUTH.dependency] = lambda: _mock_auth(project_id)
        client = TestClient(app)

        response = client.put(
            "/catalog/okf/concepts/../../etc/passwd",
            params={"projectId": project_id},
            json={"type": "Metric", "title": "Bad"},
        )
        assert response.status_code in {400, 404}
        if response.status_code == 400:
            assert "Concept id" in response.json()["detail"]


class TestVerifyAndSearch:
    def test_verify_appends_event_and_promotes_draft(self, monkeypatch):
        project_id = str(uuid.uuid4())
        concept = OkfConcept(id="metrics/revenue", type="Metric", title="Revenue", status="draft")
        _patch_knowledge_service(monkeypatch, [concept])
        app.dependency_overrides[CATALOG_WRITE_AUTH.dependency] = lambda: _mock_auth(project_id)
        client = TestClient(app)

        response = client.post(
            "/catalog/okf/concepts/metrics/revenue/verify",
            params={"projectId": project_id},
        )
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["status"] == "stable"
        assert len(body["attestation"]["verified"]) == 1
        assert body["attestation"]["verified"][0]["by"].startswith("human:")

    def test_verify_unknown_concept_returns_404(self, monkeypatch):
        project_id = str(uuid.uuid4())
        _patch_knowledge_service(monkeypatch, [])
        app.dependency_overrides[CATALOG_WRITE_AUTH.dependency] = lambda: _mock_auth(project_id)
        client = TestClient(app)

        response = client.post(
            "/catalog/okf/concepts/missing/thing/verify",
            params={"projectId": project_id},
        )
        assert response.status_code == 404

    def test_warnings_endpoint_reports_store_warnings(self, monkeypatch):
        project_id = str(uuid.uuid4())
        fake = _patch_knowledge_service(monkeypatch, [])
        fake.warnings = ["broken.md: skipped"]
        app.dependency_overrides[CATALOG_READ_AUTH.dependency] = lambda: _mock_auth(project_id)
        client = TestClient(app)

        response = client.get("/catalog/okf/warnings", params={"projectId": project_id})
        assert response.status_code == 200
        assert response.json()["warnings"] == ["broken.md: skipped"]


def _make_bundle_tar(files: dict[str, str]) -> io.BytesIO:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for name, content in files.items():
            info = tarfile.TarInfo(name=name)
            data = content.encode("utf-8")
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    buf.seek(0)
    return buf


def test_import_dry_run_reports_new_and_replaced_without_writing(monkeypatch):
    project_id = str(uuid.uuid4())
    fake = _patch_knowledge_service(
        monkeypatch,
        [OkfConcept(id="metrics/revenue", type="Metric", title="Old revenue")],
    )
    app.dependency_overrides[CATALOG_WRITE_AUTH.dependency] = lambda: _mock_auth(project_id)
    client = TestClient(app)

    buf = _make_bundle_tar(
        {
            "bundle/metrics/revenue.md": "---\ntype: Metric\ntitle: New revenue\n---\nBody.\n",
            "bundle/metrics/margin.md": "---\ntype: Metric\ntitle: Margin\n---\nBody.\n",
            "bundle/README.md": "# Notes, not a concept\n",
        }
    )
    response = client.post(
        "/catalog/okf/import",
        params={"projectId": project_id, "dryRun": "true"},
        files={"file": ("okf.tar.gz", buf, "application/gzip")},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["dryRun"] is True
    assert body["importedConceptCount"] == 2
    assert body["newConceptIds"] == ["metrics/margin"]
    assert body["replacedConceptIds"] == ["metrics/revenue"]
    # Non-concept markdown is skipped with a warning, not rejected or imported.
    assert any("README.md" in warning for warning in body["conformanceWarnings"])
    assert fake._concepts["metrics/revenue"].title == "Old revenue"
    assert "metrics/margin" not in fake._concepts
