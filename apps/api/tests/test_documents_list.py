from __future__ import annotations

from fastapi.testclient import TestClient


def test_list_documents_and_revisions_respects_project_scope(client: TestClient) -> None:
    admin = {"X-User-ID": "admin-1", "X-Roles": "admin"}
    site = client.post("/api/v1/sites", json={"code": "DOC-S1", "name": "Doc Site"}, headers=admin)
    assert site.status_code == 201
    site_id = site.json()["id"]

    public_doc = client.post(
        "/api/v1/documents",
        json={
            "document_number": "DWG-PUB-001",
            "title": "Public Drawing",
            "classification": "DRAWING",
            "site_id": site_id,
        },
        headers=admin,
    )
    assert public_doc.status_code == 201
    pub_id = public_doc.json()["id"]

    proj_doc = client.post(
        "/api/v1/documents",
        json={
            "document_number": "DWG-PRJ-001",
            "title": "Project Drawing",
            "classification": "DRAWING",
            "site_id": site_id,
            "project_id": "PRJ-SECRET",
        },
        headers=admin,
    )
    assert proj_doc.status_code == 201

    rev = client.post(
        f"/api/v1/documents/{pub_id}/revisions",
        json={"revision": "A", "description": "Initial issue"},
        headers=admin,
    )
    assert rev.status_code == 201

    viewer = {"X-User-ID": "viewer-1", "X-Roles": "viewer", "X-Site-IDs": site_id}
    listed = client.get("/api/v1/documents", headers=viewer)
    assert listed.status_code == 200
    numbers = [item["document_number"] for item in listed.json()["items"]]
    assert "DWG-PUB-001" in numbers
    assert "DWG-PRJ-001" not in numbers

    revs = client.get(f"/api/v1/documents/{pub_id}/revisions", headers=viewer)
    assert revs.status_code == 200
    assert [r["revision"] for r in revs.json()] == ["A"]
