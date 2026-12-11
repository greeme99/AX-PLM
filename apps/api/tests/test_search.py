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


def _site(client, headers, code):
    return client.post("/api/v1/sites", headers=headers, json={"code": code, "name": code}).json()


def _part(client, headers, number, site_id, name="Filter sample", project_id=None):
    response = client.post(
        "/api/v1/parts",
        headers=headers,
        json={
            "part_number": number,
            "name": name,
            "classification": "PCB",
            "site_id": site_id,
            "project_id": project_id,
        },
    )
    assert response.status_code == 201, response.text
    part = response.json()
    revision = client.post(
        f"/api/v1/parts/{part['id']}/revisions", headers=headers, json={"revision": "A"}
    )
    assert revision.status_code == 201, revision.text
    return part


def _set_revision(part_id, **values):
    from axplm.models import PartRevision

    with SessionLocal() as db:
        revisions = select(PartRevision).where(PartRevision.part_master_id == part_id)
        for revision in db.scalars(revisions):
            for key, value in values.items():
                setattr(revision, key, value)
        db.commit()


def test_search_filters_state_site_project_and_date(client, admin_headers):
    from datetime import UTC, datetime

    site_a = _site(client, admin_headers, "FA")
    site_b = _site(client, admin_headers, "FB")
    released = _part(client, admin_headers, "FLT-1", site_a["id"], project_id="PRJ-1")
    _part(client, admin_headers, "FLT-2", site_b["id"])
    _set_revision(released["id"], state="Released", updated_at=datetime(2026, 3, 10, tzinfo=UTC))

    def numbers(query):
        response = client.get(f"/api/v1/search?q=Filter&{query}", headers=admin_headers)
        assert response.status_code == 200, response.text
        return sorted(item["number"] for item in response.json()["items"])

    assert numbers("") == ["FLT-1", "FLT-2"]
    assert numbers("state=Released") == ["FLT-1"]
    assert numbers("state=Review") == []
    assert numbers(f"site_id={site_b['id']}") == ["FLT-2"]
    assert numbers("project_id=PRJ-1") == ["FLT-1"]
    assert numbers("updated_from=2026-03-10&updated_to=2026-03-10") == ["FLT-1"]
    assert numbers("updated_from=2026-03-11&state=Released") == []
    assert numbers("updated_to=2026-03-09&state=Released") == []
    bogus = client.get("/api/v1/search?q=Filter&state=Bogus", headers=admin_headers)
    assert bogus.status_code == 422
    inverted = client.get(
        "/api/v1/search?q=Filter&updated_from=2026-04-01&updated_to=2026-03-01",
        headers=admin_headers,
    )
    assert inverted.status_code == 422


def test_search_site_filter_cannot_widen_scope(client, admin_headers):
    site_a = _site(client, admin_headers, "WA")
    site_b = _site(client, admin_headers, "WB")
    _part(client, admin_headers, "WIDE-A", site_a["id"])
    _part(client, admin_headers, "WIDE-B", site_b["id"])
    headers = {"X-User-ID": "wa", "X-Roles": "designer", "X-Site-IDs": site_a["id"]}
    response = client.get(f"/api/v1/search?q=Filter&site_id={site_b['id']}", headers=headers)
    assert response.status_code == 200
    assert response.json()["items"] == []


def test_search_opensearch_hits_are_post_filtered_by_state(client, admin_headers):
    site = _site(client, admin_headers, "OS")
    released = _part(client, admin_headers, "OSF-1", site["id"])
    draft = _part(client, admin_headers, "OSF-2", site["id"])
    _set_revision(released["id"], state="Released")

    class FakeBackend:
        def search(self, *args, **kwargs):
            return [SearchHit("PartMaster", draft["id"]), SearchHit("PartMaster", released["id"])]

    app.dependency_overrides[get_search_backend] = lambda: FakeBackend()
    try:
        response = client.get("/api/v1/search?q=Filter&state=Released", headers=admin_headers)
    finally:
        app.dependency_overrides.pop(get_search_backend, None)
    assert [item["number"] for item in response.json()["items"]] == ["OSF-1"]


def test_suggest_matches_prefix_within_scope(client, admin_headers):
    site_a = _site(client, admin_headers, "SGA")
    site_b = _site(client, admin_headers, "SGB")
    _part(client, admin_headers, "SUG-100", site_a["id"], name="Power board")
    _part(client, admin_headers, "SUG-200", site_b["id"], name="Power hidden")
    _part(client, admin_headers, "XSUG-300", site_a["id"], name="Other")
    client.post(
        "/api/v1/documents",
        headers=admin_headers,
        json={
            "document_number": "SUG-DOC",
            "title": "Power spec",
            "classification": "SPECIFICATION",
            "site_id": site_a["id"],
        },
    )
    headers = {"X-User-ID": "sga", "X-Roles": "designer", "X-Site-IDs": site_a["id"]}
    response = client.get("/api/v1/search/suggest?q=SUG", headers=headers)
    assert response.status_code == 200
    assert [i["number"] for i in response.json()["items"]] == ["SUG-100", "SUG-DOC"]
    by_title = client.get("/api/v1/search/suggest?q=Power", headers=headers).json()["items"]
    assert [i["number"] for i in by_title] == ["SUG-100", "SUG-DOC"]
    only_docs = client.get("/api/v1/search/suggest?q=SUG&object_type=Document", headers=headers)
    assert [i["number"] for i in only_docs.json()["items"]] == ["SUG-DOC"]
    assert client.get("/api/v1/search/suggest?q=S", headers=headers).status_code == 422
    assert client.get("/api/v1/search/suggest?q=%25%25", headers=headers).json()["items"] == []
    nosite = {"X-User-ID": "none", "X-Roles": "designer"}
    assert client.get("/api/v1/search/suggest?q=SUG", headers=nosite).json()["items"] == []


def test_saved_search_keeps_all_filters_and_rejects_invalid(client, admin_headers):
    filters = {
        "object_type": "Document",
        "classification": "SPECIFICATION",
        "state": "Released",
        "site_id": "S1",
        "project_id": "P1",
        "updated_from": "2026-01-01",
        "updated_to": "2026-02-01",
        "ignored": "x",
    }
    created = client.post(
        "/api/v1/search/saved",
        headers=admin_headers,
        json={"name": "all", "query": "spec", "filters": filters},
    )
    assert created.status_code == 201
    saved = created.json()["filters"]
    assert saved["state"] == "Released" and saved["updated_to"] == "2026-02-01"
    assert "ignored" not in saved
    for bad in ({"state": "Bogus"}, {"updated_from": "not-a-date"}, {"object_type": "X"}):
        response = client.post(
            "/api/v1/search/saved",
            headers=admin_headers,
            json={"name": "bad", "query": "spec", "filters": bad},
        )
        assert response.status_code == 422


def test_state_filter_uses_latest_revision_only(client, admin_headers):
    site = _site(client, admin_headers, "LR")
    part = _part(client, admin_headers, "LATEST-1", site["id"])
    second = client.post(
        f"/api/v1/parts/{part['id']}/revisions", headers=admin_headers, json={"revision": "B"}
    )
    assert second.status_code == 201
    from axplm.models import PartRevision

    with SessionLocal() as db:
        old = db.scalar(
            select(PartRevision).where(
                PartRevision.part_master_id == part["id"], PartRevision.revision == "A"
            )
        )
        old.state = "Released"
        db.commit()  # Rev B stays InWork and is the latest

    def numbers(state):
        response = client.get(f"/api/v1/search?q=Filter&state={state}", headers=admin_headers)
        return [item["number"] for item in response.json()["items"]]

    assert numbers("InWork") == ["LATEST-1"]
    assert numbers("Released") == []


def test_date_filter_uses_kst_day_boundaries(client, admin_headers):
    from datetime import UTC, datetime

    site = _site(client, admin_headers, "KS")
    early = _part(client, admin_headers, "KST-EARLY", site["id"])
    late = _part(client, admin_headers, "KST-LATE", site["id"])
    # 03-09 16:00Z = 03-10 01:00 KST ; 03-10 15:30Z = 03-11 00:30 KST
    _set_revision(early["id"], updated_at=datetime(2026, 3, 9, 16, 0, tzinfo=UTC))
    _set_revision(late["id"], updated_at=datetime(2026, 3, 10, 15, 30, tzinfo=UTC))
    response = client.get(
        "/api/v1/search?q=Filter&updated_from=2026-03-10&updated_to=2026-03-10",
        headers=admin_headers,
    )
    assert [i["number"] for i in response.json()["items"]] == ["KST-EARLY"]


def test_saved_search_count_is_capped_per_user(client, admin_headers):
    for index in range(50):
        response = client.post(
            "/api/v1/search/saved",
            headers=admin_headers,
            json={"name": f"s{index}", "query": "spec", "filters": {}},
        )
        assert response.status_code == 201
    over = client.post(
        "/api/v1/search/saved",
        headers=admin_headers,
        json={"name": "one-too-many", "query": "spec", "filters": {}},
    )
    assert over.status_code == 409
    assert over.json()["code"] == "SAVED_SEARCH_LIMIT"
    other = {"X-User-ID": "other-user", "X-Roles": "designer"}
    created = client.post(
        "/api/v1/search/saved", headers=other, json={"name": "mine", "query": "spec"}
    )
    assert created.status_code == 201
