"""Local API and database tests. All company records are synthetic."""

import hashlib
import json
import os
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from research_app.desk import backup, workflow
from research_app.desk.examples import actual_example, example
from research_app.desk.server import Account, Settings, create_app, initialize
from research_app.desk.workflow import Actor, Ledger, Submission


def submit():
    return {**example(), "request_id": "desk-request-001"}


def auth(token):
    return {"Authorization": "Bearer " + token}


def decide(row, **updates):
    return {
        "action": "approve",
        "seal": row["seal"],
        "checked": True,
        "note": "覆核了全部交易口徑與假設。",
        "acknowledged": row["report"]["triggers"],
        **updates,
    }


@pytest.fixture
def desk(tmp_path):
    location = tmp_path / "private"
    initialize(location)
    config = Settings.model_validate_json((location / "settings.json").read_text())
    tokens = json.loads((location / "onboarding.json").read_text())
    for name, tenant, role in [
        ("another", "pilot", "analyst"),
        ("other", "second", "reviewer"),
    ]:
        tokens[name] = "sample-test-key-" + name
        config.accounts.append(
            Account(
                name=name,
                tenant=tenant,
                role=role,
                key_hash=hashlib.sha256(tokens[name].encode()).hexdigest(),
            )
        )
    config.domains["second"] = {"www.twse.com.tw"}
    db = location / "db.sqlite3"
    app = create_app(config, db)
    with TestClient(app, base_url="http://127.0.0.1") as client:

        def fetch(user, path="/records", obj=None, headers=None):
            hdr = {**auth(tokens[user]), **(headers or {})}
            if obj is not None:
                return client.post("/api" + path, json=obj, headers=hdr)
            return client.get("/api" + path, headers=hdr)

        yield SimpleNamespace(
            call=fetch,
            c=client,
            path=db,
            keys=tokens,
            key=bytes.fromhex(config.audit_key),
            config=config,
        )


def test_initialization_is_private(desk):
    folder = desk.path.parent
    with pytest.raises(FileExistsError):
        initialize(folder)
    if os.name == "posix":
        for f in [folder, folder / "settings.json", folder / "onboarding.json"]:
            assert f.stat().st_mode & 0o077 == 0
    assert not any(
        v in (folder / "settings.json").read_text() for v in desk.keys.values()
    )
    raw = desk.config.model_dump()
    raw["accounts"][0]["key_hash"] = raw["accounts"][1]["key_hash"]
    with pytest.raises(ValidationError):
        Settings(**raw)


def test_gate_checks_before_parsing_and_static_assets(desk):
    c = desk.c
    for page in ["/", "/desk.css", "/desk.js", "/favicon.svg", "/health"]:
        result = c.get(page)
        assert result.status_code == 200
        assert "frame-ancestors 'none'" in result.headers["content-security-policy"]
        assert result.headers["cache-control"] == "no-store"
        assert not any(k in result.text for k in desk.keys.values())
    assert c.get("/api/me").status_code == 401
    assert c.get("/health", headers={"host": "unrelated.example"}).status_code == 400
    assert c.get("/api/me", headers=auth("wrong")).status_code == 401
    assert c.post("/api/records", content=b"{").status_code == 401
    h = auth(desk.keys["analyst"])
    assert c.post("/api/records", headers=h, content="{}").status_code == 415
    assert (
        c.post("/api/records", headers=h, json={"blob": "a" * 262145}).status_code
        == 413
    )
    assert c.get("/docs", headers=h).status_code == 404
    assert c.get("/api/records", headers=[*h.items(), *h.items()]).status_code == 401
    assert c.delete("/api/records", headers=h).status_code == 405
    assert desk.call("reader", "/me").json()["role"] == "reader"
    assert desk.call("analyst", "/sample").json()["submission"] == example()


def test_preview_read_only_and_stale_guard(desk):
    f = desk.call
    pl = submit()
    assert f("reader", "/preview", pl).status_code == 403
    prev = f("analyst", "/preview", pl).json()
    assert f("reviewer").json() == []
    proof = {"X-Preview-Digest": prev["preview_digest"]}
    assert f("analyst", "/records", {**pl, "budget": 1}, proof).status_code == 409
    row = f("analyst", "/records", pl, proof).json()
    assert row["report"] == prev["report"]
    assert row["state"] == "pending"
    assert f("analyst", "/records", pl).json() == row
    assert f("analyst", "/records", {**pl, "budget": 1}).status_code == 409


def test_cross_scope_and_maker_checker(desk):
    f = desk.call
    assert f("reviewer", "/records", submit()).status_code == 403
    row = f("analyst", "/records", submit()).json()
    path = "/records/" + row["id"]
    for actor in ("reader", "another", "other"):
        assert f(actor, path).status_code == 404
        assert f(actor).json() == []
    assert len(f("reviewer").json()) == 1
    for actor, status in (("analyst", 403), ("reader", 403), ("other", 404)):
        assert f(actor, path + "/decision", decide(row)).status_code == status
    for update in [{"seal": "a" * 64}, {"checked": False}, {"acknowledged": []}]:
        assert (
            f("reviewer", path + "/decision", decide(row, **update)).status_code == 409
        )
    changed = f("reviewer", path + "/decision", decide(row)).json()
    assert changed["state"] == "approved"
    assert f("reviewer", path + "/decision", decide(row)).status_code == 409
    public = f("reader", path).json()
    assert (
        len(public["audit"]) == 2
        and "actions" not in public
        and "submission" not in public
    )
    assert public["audit"][1]["previous"] == row["seal"]
    assert f("other", path).status_code == 404


def test_same_actor_cannot_self_approve_if_role_changes(desk):
    f = desk.call
    row = f("analyst", "/records", submit()).json()
    desk.config.accounts[0].role = "reviewer"
    assert (
        f("analyst", "/records/" + row["id"] + "/decision", decide(row)).status_code
        == 403
    )


def test_return_and_immutable_revision(desk):
    f = desk.call
    row = f("analyst", "/records", submit()).json()
    link = "/records/" + row["id"]
    amended = {
        **submit(),
        "request_id": "amended-req-001",
        "budget": 1,
        "parent": row["id"],
    }
    assert f("analyst", "/records", amended).status_code == 409
    assert (
        f(
            "reviewer", link + "/decision", decide(row, action="return", checked=False)
        ).json()["state"]
        == "returned"
    )
    assert f("another", "/records", amended).status_code == 404
    revised = f("analyst", "/records", amended).json()
    assert revised["id"] != row["id"]
    assert revised["submission"]["parent"] == row["id"]
    assert f("analyst", link).json()["report"] == row["report"]
    assert f("reader").json() == []


def test_missing_denominator_blocks_approval(desk):
    pl = submit()
    for q in pl["data"]["packet"]["quarters"]:
        q.update(shares_m=None, eps=0.0)
    row = desk.call("analyst", "/records", pl).json()
    assert row["decision"] == "blocked"
    assert row["report"]["v3"]["eps"] is None
    assert (
        desk.call(
            "reviewer", "/records/" + row["id"] + "/decision", decide(row)
        ).status_code
        == 409
    )


@pytest.mark.parametrize(
    "url",
    [
        "https://example.org.evil.test",
        "https://example.org:8081/test",
        "https://example.org@localhost/test",
        "file:///etc/passwd",
    ],
)
def test_source_policy_applies_to_unused_catalog(desk, url):
    pl = submit()
    pl["budget"] = 0
    pl["catalog"][0]["source"] = url
    assert desk.call("analyst", "/records", pl).status_code == 422
    assert desk.call("reviewer").json() == []


def research(obj):
    return {
        **json.loads(json.dumps(obj).replace("example.org", "www.twse.com.tw")),
        "origin": "research",
    }


@pytest.mark.parametrize("laboratory", [False, True])
def test_settlement_does_not_promote_retroactive_rows(desk, laboratory):
    f = desk.call
    assert (
        f("analyst", "/records", {**submit(), "origin": "research"}).status_code == 422
    )
    pl = submit() if laboratory else research(submit())
    r = f("analyst", "/records", pl).json()
    path = "/records/" + r["id"]
    actual = actual_example()
    if not laboratory:
        actual["actual"]["source"] = "https://www.twse.com.tw/quarter"
    target = path + "/settlement"
    assert f("reviewer", target, {**actual, "seal": r["seal"]}).status_code == 409
    approval = f("reviewer", path + "/decision", decide(r)).json()
    data = {**actual, "seal": approval["seal"]}
    for changed in (
        {"basis": "diluted"},
        {"code": "0022"},
        {"actual": {**data["actual"], "period": "2025Q2", "published": "2025-08-30"}},
    ):
        assert f("reviewer", target, {**data, **changed}).status_code == 422
    assert f("analyst", target, data).status_code == 403
    done = f("reviewer", target, data).json()
    assert done["state"] == "settled"
    assert f("reader", path).json()["actual_locator"] == data["locator"]
    assert f("reviewer", target, data).status_code == 409
    ledger = Ledger(desk.path, desk.key, desk.config.domains)
    with ledger.transaction() as db:
        assert (
            ledger._history(
                db,
                Actor("pilot", "analyst", "analyst"),
                Submission(**research(submit())),
            )
            == []
        )


def test_true_forward_only_with_approval_before_disclosure(desk, monkeypatch):
    f = desk.call
    stamps = iter(
        [
            "2025-09-20T00:10:00+00:00",
            "2025-09-21T00:10:00+00:00",
            "2025-10-23T00:10:00+00:00",
        ]
    )
    monkeypatch.setattr(workflow, "_stamp", lambda: next(stamps))
    pl = research(submit())
    r = f("analyst", "/records", pl).json()
    path = "/records/" + r["id"]
    approved = f("reviewer", path + "/decision", decide(r)).json()
    actual = actual_example()
    actual["actual"]["source"] = "https://www.twse.com.tw/synthetic"
    assert (
        f(
            "reviewer", path + "/settlement", {**actual, "seal": approved["seal"]}
        ).status_code
        == 200
    )
    ledger = Ledger(desk.path, desk.key, desk.config.domains)
    with ledger.transaction() as db:
        h = ledger._history(db, Actor("pilot", "analyst", "analyst"), Submission(**pl))
        assert len(h) == 1
        assert (
            ledger._history(db, Actor("second", "analyst", "analyst"), Submission(**pl))
            == []
        )
    assert h[0].code == "0001"


def test_racing_retry_is_one_record_and_one_decision(desk):
    f = desk.call
    with ThreadPoolExecutor(4) as pool:
        rows = list(
            pool.map(lambda _: f("analyst", "/records", submit()).json(), range(8))
        )
        assert len({r["id"] for r in rows}) == 1
        path = "/records/" + rows[0]["id"] + "/decision"
        statuses = list(
            pool.map(lambda r: f("reviewer", path, decide(r)).status_code, rows)
        )
    assert sorted(statuses) == [200] + [409] * 7
    assert len(f("reader").json()) == 1


def test_journal_protection_and_audit(desk):
    row = desk.call("analyst", "/records", submit()).json()
    with closing(sqlite3.connect(desk.path)) as db:
        for cmd in ["DELETE FROM journal", "UPDATE journal SET stamp='bad'"]:
            with pytest.raises(sqlite3.IntegrityError):
                db.execute(cmd)
        db.executescript("DROP TRIGGER no_update; UPDATE journal SET stamp='tampered';")
    assert desk.call("analyst", "/records/" + row["id"]).status_code == 409
    with pytest.raises(ValueError):
        backup.inspect(desk.path, desk.key)


def test_recovery_in_an_empty_directory(desk, tmp_path):
    row = desk.call("analyst", "/records", submit()).json()
    snapshot = tmp_path / "snapshot"
    receipt = backup.backup(desk.path, snapshot, desk.key)
    assert receipt["events"] == receipt["tickets"] == 1
    assert not (snapshot / "settings.json").exists()
    assert backup.verify(snapshot, desk.key) == receipt
    with pytest.raises(ValueError):
        backup.verify(snapshot, b"9" * 32)
    restore = tmp_path / "restored.sqlite3"
    assert backup.restore(snapshot, restore, desk.key) == receipt
    reader = Ledger(restore, desk.key, desk.config.domains)
    assert reader.detail(Actor("pilot", "analyst", "analyst"), row["id"]) == row
    with pytest.raises(FileExistsError):
        backup.restore(snapshot, restore, desk.key)
    with pytest.raises(FileExistsError):
        backup.backup(desk.path, snapshot, desk.key)
    (snapshot / "receipt.json").write_text("{}")
    with pytest.raises(ValueError):
        backup.verify(snapshot, desk.key)


def test_offline_access_administration(tmp_path):
    from research_app.desk.admin import manage

    folder = tmp_path / "ops"
    initialize(folder)

    def read():
        return Settings.model_validate_json((folder / "settings.json").read_bytes())

    def status(token):
        with TestClient(
            create_app(read(), folder / "desk.sqlite3"), base_url="http://localhost"
        ) as c:
            return c.get("/api/me", headers=auth(token)).status_code

    old = read()

    def enroll(cmd, role=None):
        f = manage(folder, cmd, "pilot", "researcher01", role)
        return json.loads(f.read_text())["token"]

    first = enroll("issue", "analyst")
    assert status(first) == 200
    with pytest.raises(ValueError):
        manage(folder, "issue", "pilot", "Researcher01", "reviewer")
    with pytest.raises(ValueError):
        manage(folder, "rotate", "pilot", "researcher01", "reviewer")
    rotated = enroll("rotate")
    assert status(first) == 401 and status(rotated) == 200
    assert manage(folder, "revoke", "pilot", "researcher01") is None
    assert status(rotated) == 401 and read().audit_key == old.audit_key
    with pytest.raises(ValueError):
        manage(folder, "issue", "pilot", "researcher01", "reviewer")


def test_offline_access_rejects_unsafe_workspace(tmp_path):
    from research_app.desk.admin import manage

    folder = tmp_path / "ops"
    initialize(folder)
    cfg = folder / "settings.json"
    original = cfg.read_bytes()
    with pytest.raises(ValueError):
        manage(folder, "issue", "unknown", "account01", "reader")
    assert cfg.read_bytes() == original
    assert not list(folder.glob("enroll-*.json"))
    assert not (folder / "admin.lock").exists()


def test_csv_ledger_link_and_access(desk):
    for role in ["reader", "reviewer"]:
        assert desk.call(role, "/intake/template").status_code == 403
        assert desk.call(role, "/intake", {"csv_text": "invalid"}).status_code == 403
    tmp = desk.call("analyst", "/intake/template").json()
    assert (
        desk.call(
            "analyst",
            "/intake",
            {"csv_text": tmp["csv_text"].replace("example.org", "invalid.example", 1)},
        ).status_code
        == 422
    )
    ok = desk.call("analyst", "/intake", tmp)
    assert ok.status_code == 200
    assert not desk.call("analyst").json()
    result = ok.json()
    sub = dict(result["submission"], request_id="receipt-check-001")
    assert tmp["csv_text"] == sub["intake_csv"]
    origin = desk.call("analyst", "/preview", sub).json()
    assert origin["report"]["intake"] == result["audit"]
    assert not desk.call("analyst").json()
    forged = json.loads(json.dumps(sub))
    forged["data"]["packet"]["quarters"][-1]["gross_m"] += 1
    for path in ("/preview", "/records"):
        assert desk.call("analyst", path, forged).status_code == 422
    rec = desk.call(
        "analyst", "/records", sub, {"x-preview-digest": origin["preview_digest"]}
    ).json()
    assert len(rec["sources"]) == 53
    assert all(s["obtained"] >= s["as_of"] for s in rec["sources"])
    assert rec["submission"]["intake_csv"] == tmp["csv_text"]
    endpoint = "/records/" + rec["id"]
    assert desk.call("reviewer", endpoint + "/decision", decide(rec)).status_code == 200
    visible = desk.call("reader", endpoint).json()
    assert "submission" not in visible and "intake_csv" not in json.dumps(visible)
    assert visible["report"]["intake"] == result["audit"]
