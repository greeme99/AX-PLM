from types import SimpleNamespace

from sqlalchemy import select

from axplm.config import Settings
from axplm.database import SessionLocal
from axplm.main import app
from axplm.models import OutboxEvent
from axplm.search import OpenSearchBackend, SearchHit, SearchUnavailable, get_search_backend


class RecordingSearchBackend(OpenSearchBackend):
    def __init__(self):
        super().__init__(Settings(opensearch_url="http://search.test"))
        self.requests = []

    def _request(self, method, path, payload=None):
        self.requests.append((method, path, payload))
        return {
            "hits": {"hits": [{"_source": {"object_type": "PartMaster", "object_id": "part-1"}}]}
        }


def test_opensearch_query_contains_acl_filters():
    backend = RecordingSearchBackend()
    hits = backend.search(
        "전원 보드",
        site_ids={"SITE-A"},
        project_ids={"PROJECT-A"},
        limit=20,
    )
    assert hits == [SearchHit("PartMaster", "part-1")]
    payload = backend.requests[0][2]
    filters = payload["query"]["bool"]["filter"]
    assert {"terms": {"site_id": ["SITE-A"]}} in filters
    assert filters[1]["bool"]["minimum_should_match"] == 1


def test_search_revalidates_opensearch_hits_against_database_scope(client, admin_headers):
    site_a = client.post(
        "/api/v1/sites", headers=admin_headers, json={"code": "SA", "name": "Site A"}
    ).json()
    site_b = client.post(
        "/api/v1/sites", headers=admin_headers, json={"code": "SB", "name": "Site B"}
    ).json()

    def create_part(number, site_id):
        return client.post(
            "/api/v1/parts",
            headers=admin_headers,
            json={
                "part_number": number,
                "name": "전원 보드",
                "classification": "PCB",
                "site_id": site_id,
            },
        ).json()

    visible = create_part("SEARCH-A", site_a["id"])
    hidden = create_part("SEARCH-B", site_b["id"])

    class FakeBackend:
        def search(self, *args, **kwargs):
            return [
                SearchHit("PartMaster", hidden["id"]),
                SearchHit("PartMaster", visible["id"]),
            ]

    app.dependency_overrides[get_search_backend] = lambda: FakeBackend()
    try:
        response = client.get(
            "/api/v1/search?q=전원",
            headers={"X-User-ID": "site-a", "X-Roles": "designer", "X-Site-IDs": site_a["id"]},
        )
    finally:
        app.dependency_overrides.pop(get_search_backend, None)
    assert response.status_code == 200
    assert response.json()["mode"] == "opensearch"
    assert [item["number"] for item in response.json()["items"]] == ["SEARCH-A"]


def test_database_search_excludes_project_records_without_project_scope(client, admin_headers):
    site = client.post(
        "/api/v1/sites", headers=admin_headers, json={"code": "SP", "name": "Search Site"}
    ).json()

    def create_part(number, project_id=None):
        return client.post(
            "/api/v1/parts",
            headers=admin_headers,
            json={
                "part_number": number,
                "name": "Scoped search sample",
                "classification": "PCB",
                "site_id": site["id"],
                "project_id": project_id,
            },
        ).json()

    visible = create_part("SCOPE-PUBLIC")
    hidden = create_part("SCOPE-PROJECT", "PROJECT-A")
    visible_document = client.post(
        "/api/v1/documents",
        headers=admin_headers,
        json={
            "document_number": "DOC-PUBLIC",
            "title": "Scoped document sample",
            "classification": "SPECIFICATION",
            "site_id": site["id"],
        },
    ).json()
    hidden_document = client.post(
        "/api/v1/documents",
        headers=admin_headers,
        json={
            "document_number": "DOC-PROJECT",
            "title": "Scoped document sample",
            "classification": "SPECIFICATION",
            "site_id": site["id"],
            "project_id": "PROJECT-A",
        },
    ).json()
    scoped_headers = {
        "X-User-ID": "site-user",
        "X-Roles": "designer",
        "X-Site-IDs": site["id"],
    }

    assert client.get(f"/api/v1/parts/{hidden['id']}", headers=scoped_headers).status_code == 404
    assert (
        client.get(f"/api/v1/documents/{hidden_document['id']}", headers=scoped_headers).status_code
        == 404
    )
    response = client.get("/api/v1/search?q=Scoped", headers=scoped_headers)

    assert response.status_code == 200
    assert [(item["object_type"], item["number"]) for item in response.json()["items"]] == [
        ("PartMaster", visible["part_number"]),
        ("Document", visible_document["document_number"]),
    ]


def test_search_degrades_to_database_and_includes_documents(client, admin_headers):
    document = client.post(
        "/api/v1/documents",
        headers=admin_headers,
        json={
            "document_number": "SPEC-POWER-1",
            "title": "전원 보드 사양서",
            "classification": "SPECIFICATION",
        },
    )
    assert document.status_code == 201

    class FailingBackend:
        def search(self, *args, **kwargs):
            raise SearchUnavailable("offline")

    app.dependency_overrides[get_search_backend] = lambda: FailingBackend()
    try:
        response = client.get("/api/v1/search?q=사양서", headers=admin_headers)
    finally:
        app.dependency_overrides.pop(get_search_backend, None)
    assert response.status_code == 200
    assert response.json()["mode"] == "degraded-database"
    assert response.json()["items"][0]["object_type"] == "Document"


def test_part_creation_queues_search_projection_event(client, admin_headers, monkeypatch):
    monkeypatch.setattr("axplm.services.get_settings", lambda: SimpleNamespace(search_enabled=True))
    response = client.post(
        "/api/v1/parts",
        headers=admin_headers,
        json={
            "part_number": "INDEX-100",
            "name": "색인 대상 품목",
            "classification": "ELECTRONIC",
        },
    )
    assert response.status_code == 201
    with SessionLocal() as db:
        event = db.scalar(
            select(OutboxEvent).where(OutboxEvent.event_type == "com.axplm.search.record.upsert.v1")
        )
        assert event is not None
        assert event.aggregate_id == response.json()["id"]
        assert event.payload["data"]["number"] == "INDEX-100"
