from sqlalchemy import select

from axplm.database import SessionLocal
from axplm.models import BomBaseline, BomBaselineLine


def make_part(client, headers, number, revision="A", **extra):
    part = client.post(
        "/api/v1/parts",
        headers=headers,
        json={"part_number": number, "name": number, "classification": "ELECTRONIC", **extra},
    )
    assert part.status_code == 201, part.text
    created = client.post(
        f"/api/v1/parts/{part.json()['id']}/revisions",
        headers=headers,
        json={"revision": revision},
    )
    assert created.status_code == 201, created.text
    return part.json(), created.json()


def add_line(client, headers, parent, child, find_number, **extra):
    response = client.post(
        f"/api/v1/revisions/{parent['id']}/bom-lines",
        headers=headers,
        json={
            "child_revision_id": child["id"],
            "find_number": find_number,
            "quantity": "1",
            **extra,
        },
    )
    assert response.status_code == 201, response.text


def release(client, headers, revision, number):
    transition = client.post(
        f"/api/v1/revisions/{revision['id']}/transitions",
        headers={**headers, "If-Match": '"1"'},
        json={"target_state": "Review", "reason": "ready"},
    )
    assert transition.status_code == 200, transition.text
    change = client.post(
        "/api/v1/changes",
        headers=headers,
        json={
            "change_number": number,
            "change_type": "ECO",
            "title": number,
            "reason": "release",
            "affected_revision_ids": [revision["id"]],
        },
    ).json()
    version = 1
    for index, state in enumerate(
        ["ImpactAnalysis", "Approval", "Scheduled", "Implemented", "Released"], start=1
    ):
        response = client.post(
            f"/api/v1/changes/{change['id']}/transitions",
            headers={**headers, "If-Match": f'"{version}"', "Idempotency-Key": f"{number}-{index}"},
            json={"target_state": state, "reason": state},
        )
        assert response.status_code == 200, response.text
        version += 1
        if state == "Approval":
            approval = client.get("/api/v1/approvals/inbox", headers=headers).json()[0]
            decided = client.post(
                f"/api/v1/approvals/{approval['id']}/decisions",
                headers={**headers, "If-Match": '"1"', "Idempotency-Key": f"{number}-approve"},
                json={"decision": "Approve", "reason": "approved"},
            )
            assert decided.status_code == 200, decided.text


def released_pair(client, headers, find_number_c3="0030", project_id=None, site_id=None):
    extra = {k: v for k, v in {"project_id": project_id, "site_id": site_id}.items() if v}
    _, c1 = make_part(client, headers, "RL-C1")
    _, c2 = make_part(client, headers, "RL-C2")
    _, c3 = make_part(client, headers, "RL-C3")
    _, c4 = make_part(client, headers, "RL-C4")
    part, rev_a = make_part(client, headers, "RL-ASM", **extra)
    add_line(client, headers, rev_a, c1, "0010", reference_designators="R1")
    add_line(client, headers, rev_a, c2, "0020")
    add_line(client, headers, rev_a, c3, find_number_c3)
    release(client, headers, rev_a, "ECO-RL-A")

    rev_b = client.post(
        f"/api/v1/parts/{part['id']}/revisions", headers=headers, json={"revision": "B"}
    ).json()
    add_line(
        client,
        headers,
        rev_b,
        c1,
        "0010",
        reference_designators="R1,R2",
        effective_from="2026-01-01T00:00:00Z",
    )
    add_line(client, headers, rev_b, c2, "0025")
    add_line(client, headers, rev_b, c4, "0040")
    release(client, headers, rev_b, "ECO-RL-B")
    return rev_a, rev_b


def by_find(result):
    return {item["find_number"]: item for item in result["items"]}


def test_revision_compare_reports_spec_changes_moves_adds_and_removals(client, admin_headers):
    rev_a, rev_b = released_pair(client, admin_headers)

    response = client.get(
        f"/api/v1/revisions/{rev_a['id']}/compare/{rev_b['id']}", headers=admin_headers
    )

    assert response.status_code == 200, response.text
    result = response.json()
    items = by_find(result)
    assert items["0010"]["change"] == "modified"
    assert items["0010"]["changed_fields"] == ["effective_from", "reference_designators"]
    assert items["0025"]["change"] == "moved"
    assert items["0025"]["previous_find_number"] == "0020"
    assert items["0025"]["changed_fields"] == ["find_number"]
    assert items["0030"]["change"] == "removed"
    assert items["0040"]["change"] == "added"
    assert "0020" not in items
    assert result["counts"] == {"added": 1, "removed": 1, "modified": 1, "moved": 1}


def test_revision_compare_rejects_draft_revisions(client, admin_headers):
    rev_a, _ = released_pair(client, admin_headers)
    _, draft = make_part(client, admin_headers, "RL-DRAFT")

    response = client.get(
        f"/api/v1/revisions/{rev_a['id']}/compare/{draft['id']}", headers=admin_headers
    )

    assert response.status_code == 409
    assert response.json()["code"] == "REVISION_NOT_RELEASED"
    missing = client.get(f"/api/v1/revisions/{rev_a['id']}/compare/nope", headers=admin_headers)
    assert missing.status_code == 404


def test_revision_compare_hides_out_of_scope_parts(client, admin_headers):
    site = client.post(
        "/api/v1/sites", headers=admin_headers, json={"code": "RL", "name": "Redline Site"}
    ).json()
    rev_a, rev_b = released_pair(client, admin_headers, project_id="PROJECT-A", site_id=site["id"])
    scoped = {"X-User-ID": "site-user", "X-Roles": "designer", "X-Site-IDs": site["id"]}

    response = client.get(f"/api/v1/revisions/{rev_a['id']}/compare/{rev_b['id']}", headers=scoped)

    assert response.status_code == 404


def test_baseline_compare_matches_and_skips_unrecorded_spec(client, admin_headers):
    rev_a, rev_b = released_pair(client, admin_headers)
    baselines = {
        item["revision_id"]: item["id"]
        for rev in (rev_a, rev_b)
        for item in client.get(
            f"/api/v1/revisions/{rev['id']}/bom-baselines", headers=admin_headers
        ).json()
    }
    path = f"/api/v1/bom-baselines/{baselines[rev_a['id']]}/compare/{baselines[rev_b['id']]}"

    recorded = client.get(path, headers=admin_headers).json()
    assert by_find(recorded)["0010"]["changed_fields"] == [
        "effective_from",
        "reference_designators",
    ]
    assert recorded["counts"] == {"added": 1, "removed": 1, "modified": 1, "moved": 1}

    with SessionLocal() as db:
        baseline = db.get(BomBaseline, baselines[rev_a["id"]])
        for line in db.scalars(
            select(BomBaselineLine).where(BomBaselineLine.baseline_id == baseline.id)
        ):
            line.spec_recorded = False
        db.commit()

    legacy = client.get(path, headers=admin_headers).json()
    # 기록되지 않은 옛 기준선과는 참조지정자·효력일을 비교하지 않아 0010은 변경 없음이다.
    assert "0010" not in by_find(legacy)
    assert by_find(legacy)["0025"]["change"] == "moved"


def test_baseline_checksum_includes_recorded_line_spec(client, admin_headers):
    _, child = make_part(client, admin_headers, "RL-CHECKSUM-CHILD")
    part, rev_a = make_part(client, admin_headers, "RL-CHECKSUM-ASM")
    add_line(client, admin_headers, rev_a, child, "0010", reference_designators="R1")
    release(client, admin_headers, rev_a, "ECO-RL-CHECKSUM-A")

    rev_b = client.post(
        f"/api/v1/parts/{part['id']}/revisions", headers=admin_headers, json={"revision": "B"}
    ).json()
    add_line(client, admin_headers, rev_b, child, "0010", reference_designators="R1,R2")
    release(client, admin_headers, rev_b, "ECO-RL-CHECKSUM-B")

    baseline_a = client.get(
        f"/api/v1/revisions/{rev_a['id']}/bom-baselines", headers=admin_headers
    ).json()[0]
    baseline_b = client.get(
        f"/api/v1/revisions/{rev_b['id']}/bom-baselines", headers=admin_headers
    ).json()[0]
    assert baseline_a["checksum"] != baseline_b["checksum"]


def test_csv_export_escapes_spreadsheet_formulas(client, admin_headers):
    rev_a, rev_b = released_pair(client, admin_headers, find_number_c3="=SUM(1)")

    response = client.get(
        f"/api/v1/revisions/{rev_a['id']}/compare/{rev_b['id']}/export.csv",
        headers=admin_headers,
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    body = response.text.lstrip("﻿")
    assert body.splitlines()[0] == (
        "find_number,previous_find_number,change,changed_fields,before,after"
    )
    assert "\n'=SUM(1),,removed," in body
    assert "\n=SUM" not in body


def test_redline_omits_children_outside_the_callers_scope(client, admin_headers):
    site = client.post(
        "/api/v1/sites", headers=admin_headers, json={"code": "RC", "name": "Child Scope Site"}
    ).json()
    # 상위 품목은 사업장 범위 안, 하위 품목은 사업장 미지정이라 범위 밖이다.
    rev_a, rev_b = released_pair(client, admin_headers, site_id=site["id"])
    scoped = {"X-User-ID": "site-user", "X-Roles": "designer", "X-Site-IDs": site["id"]}
    path = f"/api/v1/revisions/{rev_a['id']}/compare/{rev_b['id']}"

    admin_result = client.get(path, headers=admin_headers).json()
    scoped_result = client.get(path, headers=scoped)
    csv_result = client.get(path + "/export.csv", headers=scoped)

    assert admin_result["counts"]["moved"] == 1
    assert scoped_result.status_code == 200
    assert scoped_result.json()["items"] == []
    assert "RL-C" not in csv_result.text
