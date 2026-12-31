"""Twelve real native briefs, followed by a source-grounded audit.

No examples are promoted to cases. Local CLI checks are not a provider smoke test.
Only ``run`` produces research drafts, through the production ``briefs.write`` entry point.
An explicitly requested preflight may make one tiny native connectivity call.
"""
from __future__ import annotations

from collections import Counter
from datetime import date, datetime, timezone
import hashlib
import json
from math import isfinite
import os
from pathlib import Path
import re
import shutil
import subprocess
from typing import ClassVar, Literal
from urllib.parse import parse_qsl, urlsplit

from research_app import adapters, briefs, codex_receipts, product_revenue, tw_open_data
from research_app.schema import Schema

HERE = Path(__file__).resolve().parent
DEFAULT_OUTPUT = HERE / "output"
EXPECTED_CASES = 12
STRATA = ("contract", "capacity", "results", "financing")
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z")
MODEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/+-]{0,199}\Z")
VERSION = re.compile(r"\bcodex-cli\s+([0-9]+(?:\.[0-9]+)+(?:[-+][A-Za-z0-9._-]+)?)\b")
PROBE_REPLY = "NATIVE_PREFLIGHT_OK"
PUBLIC_IDENTITY_FIELDS = {
    "mode", "model", "prompt_version", "token_efficiency", "token_value_chars", "token_cost_per_100",
    "token_weights", "token_extra_budget", "token_cache_discount", "token_omission_chars",
    "evidence_verification", "evidence_repair",
}
REPAIR_FIELDS = {"version", "max_rounds", "token_budget", "local_retrieval", "rewrite", "external_search", "numerical_verification"}


class NativeProbe(Schema):
    generation_timeout: ClassVar[int] = 45
    reply: Literal["NATIVE_PREFLIGHT_OK"]


class AuditInputError(ValueError):
    """A short, non-sensitive input diagnostic suitable for the CLI."""


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def current_code_hashes():
    return {"briefs": digest(briefs.__file__), "adapters": digest(adapters.__file__), "codex_receipts": digest(codex_receipts.__file__),
            "product_revenue": digest(product_revenue.__file__), "tw_open_data": digest(tw_open_data.__file__),
            "harness": digest(__file__), "protocol": digest(HERE / "PROTOCOL.md")}


def native_settings(engine, local):
    """Freeze actual request settings; never copy arbitrary identity/auth fields."""
    identity = getattr(engine, "identity", None)
    if not isinstance(identity, dict) or set(identity) - PUBLIC_IDENTITY_FIELDS:
        raise AuditInputError("unsupported_native_identity_fields")
    public = {}
    for key, value in identity.items():
        if key == "evidence_repair":
            if (not isinstance(value, dict) or set(value) - REPAIR_FIELDS
                    or any(type(v) not in (int, bool) for v in value.values())):
                raise AuditInputError("invalid_native_identity_settings")
            public[key] = dict(value)
        elif (value is None or type(value) in (int, bool)
              or (type(value) is float and isfinite(value)) or (isinstance(value, str) and MODEL.fullmatch(value))):
            public[key] = value
        else:
            raise AuditInputError("invalid_native_identity_settings")
    effort, timeout = getattr(engine, "reasoning_effort", None), getattr(engine, "call_timeout", None)
    if (effort is not None and not (isinstance(effort, str) and MODEL.fullmatch(effort))
            or timeout is not None and not (type(timeout) in (int, float) and isfinite(timeout) and timeout > 0)):
        raise AuditInputError("invalid_native_execution_settings")
    return {"requested_model": engine.model, "reasoning_effort": effort, "call_timeout": timeout,
            "identity": public, "cli_version": local.get("cli_version"), "executable_sha256": local.get("executable_sha256")}


def read(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise AuditInputError("cannot_read_json") from exc


def put(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def record_probe(output, result):
    path = Path(output) / "runtime_probes.json"
    history = read(path) if path.exists() else []
    if not isinstance(history, list):
        raise AuditInputError("invalid_runtime_probe_history")
    put(path, history + [{"recorded_at": now(), **result}])


def public_url(value):
    if not isinstance(value, str):
        return False
    try:
        parts = urlsplit(value)
        return (parts.scheme in ("http", "https") and bool(parts.netloc)
                and not parts.username and not parts.password
                and not any(k.lower() in ("api_key", "apikey", "token", "access_token", "authorization", "signature")
                            for k, _ in parse_qsl(parts.query)))
    except ValueError:
        return False


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def timestamp(value):
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed if parsed.tzinfo is not None else None
    except (ValueError, AttributeError, TypeError):
        return None


def source_ok(row, base):
    """Require an actual local original-source snapshot, not a URL or a paraphrase alone."""
    if (not isinstance(row, dict) or not ID.fullmatch(str(row.get("id", "")))
            or not public_url(row.get("url")) or row.get("primary") is not True
            or row.get("role") not in ("event", "baseline", "audit")
            or not timestamp(row.get("captured_at")) or not nonempty(row.get("snapshot"))):
        raise AuditInputError("invalid_original_source")
    relative = Path(row["snapshot"])
    path = (base / relative).resolve()
    if relative.is_absolute() or not path.is_relative_to(base.resolve()):
        raise AuditInputError("source_snapshot_must_be_local_relative_path")
    if not path.is_file() or path.stat().st_size == 0:
        raise AuditInputError("original_source_snapshot_missing")
    if row.get("sha256") != digest(path):
        raise AuditInputError("original_source_snapshot_hash_mismatch")
    return {key: row[key] for key in ("id", "url", "primary", "role", "captured_at", "snapshot", "sha256")}


def load_manifest(path):
    path = Path(path).resolve()
    body = read(path)
    if not isinstance(body, dict) or body.get("schema_version") != 1:
        raise AuditInputError("unsupported_manifest_schema")
    frozen = timestamp(body.get("frozen_at"))
    if not frozen or frozen > datetime.now(timezone.utc):
        raise AuditInputError("manifest_needs_past_frozen_at")
    if body.get("run_kind") not in ("native_live", "fixture", "replay"):
        raise AuditInputError("manifest_needs_explicit_run_kind")
    rows = body.get("cases")
    if not isinstance(rows, list) or len(rows) != EXPECTED_CASES:
        raise AuditInputError("manifest_must_have_exactly_12_cases")
    cases, ids, issuers = [], set(), set()
    for row in rows:
        if not isinstance(row, dict) or not ID.fullmatch(str(row.get("case_id", ""))):
            raise AuditInputError("invalid_case_id")
        case_id, issuer = row["case_id"], row.get("issuer")
        if (case_id in ids or not nonempty(issuer) or issuer.strip().casefold() in issuers
                or row.get("stratum") not in STRATA or row.get("freshness_checked") is not True):
            raise AuditInputError("cases_need_distinct_issuers_and_recorded_selection")
        try:
            event_date = date.fromisoformat(row["event_date"])
            request = briefs.BriefInput.model_validate(row["request"]).model_dump(mode="json")
        except (KeyError, TypeError, ValueError) as exc:
            raise AuditInputError("invalid_event_or_product_request") from exc
        if event_date > frozen.date():
            raise AuditInputError("event_after_manifest_freeze")
        if not isinstance(row.get("sources"), list):
            raise AuditInputError("case_needs_original_sources")
        sources = [source_ok(s, path.parent) for s in row["sources"]]
        if (len(sources) < 2 or not {"event", "baseline"} <= {s["role"] for s in sources}
                or len({s["id"] for s in sources}) != len(sources)
                or len({s["url"] for s in sources}) < 2):
            raise AuditInputError("case_needs_event_and_baseline_original_sources")
        if any(timestamp(s["captured_at"]) > frozen for s in sources):
            raise AuditInputError("initial_source_captured_after_freeze")
        cases.append({"case_id": case_id, "issuer": issuer.strip(), "stratum": row["stratum"],
                      "event_date": event_date.isoformat(), "request": request, "sources": sources})
        ids.add(case_id)
        issuers.add(issuer.strip().casefold())
    if Counter(c["stratum"] for c in cases) != Counter(dict.fromkeys(STRATA, 3)):
        raise AuditInputError("manifest_needs_three_cases_per_stratum")
    return {"schema_version": 1, "run_kind": body["run_kind"], "frozen_at": body["frozen_at"],
            "manifest_sha256": digest(path), "cases": cases}


def native_preflight(*, env=None, runner=None, which=None):
    """Local checks only. Never reads credentials or calls ``codex exec`` for generation."""
    env, runner, which = os.environ if env is None else env, runner or subprocess.run, which or shutil.which
    mode = env.get("RESEARCH_MODE", "fixture")
    model = env.get("RESEARCH_CODEX_MODEL", "")
    out = {"status": "blocked", "mode": mode if mode in ("codex", "live", "fixture") else "unknown",
           "requested_model": model if MODEL.fullmatch(model) else None,
           "model_calls": 0, "provider_access": "not_tested", "cli_version": None,
           "executable_sha256": None, "authenticated": None, "checks": []}
    if mode != "codex":
        return out | {"reason": "native_codex_mode_required"}
    if not MODEL.fullmatch(model):
        return out | {"reason": "explicit_native_model_required"}
    executable = which("codex")
    if not executable:
        return out | {"reason": "codex_not_found"}
    try:
        out["executable_sha256"] = digest(Path(executable).resolve())
    except OSError:
        return out | {"reason": "codex_executable_unreadable"}
    for name, suffix in (("version", ["--version"]), ("login_status", ["login", "status"]),
                         ("exec_help", ["exec", "--help"])):
        try:
            proc = runner([executable, *suffix], capture_output=True, text=True, timeout=15)
        except (OSError, subprocess.SubprocessError):
            out["checks"].append({"check": name, "returncode": None, "status": "failed"})
            return out | {"reason": "native_cli_check_failed"}
        ok = proc.returncode == 0
        # Do not retain stdout/stderr: even login status may contain account or token material.
        out["checks"].append({"check": name, "returncode": proc.returncode, "status": "passed" if ok else "failed"})
        if name == "version":
            found = VERSION.search((proc.stdout or "") + "\n" + (proc.stderr or ""))
            out["cli_version"] = found[0] if found else None
            ok = ok and bool(found)
        elif name == "login_status":
            out["authenticated"] = ok
        if not ok:
            diagnostic = (proc.stdout or "") + "\n" + (proc.stderr or "")
            reason = "read_only_filesystem" if "EROFS" in diagnostic or "read-only file system" in diagnostic.lower() else "native_cli_check_failed"
            return out | {"reason": reason}
    return out | {"status": "ready_local_checks", "reason": None}


def probe_native_runtime(adapter=None):
    """One explicitly authorized, tool-free native probe; never a research case."""
    engine = adapter if adapter is not None else adapters.Codex()
    if not isinstance(engine, adapters.Codex) or not MODEL.fullmatch(getattr(engine, "model", "")):
        return {"status": "blocked", "reason": "explicit_native_codex_required", "attempts": 0, "execution": None}
    scoped = adapters.with_call_receipts(engine)
    scoped.call_timeout = 45
    result, problem = None, None
    try:
        result = scoped._generate(NativeProbe, "Return exactly {\"reply\":\"NATIVE_PREFLIGHT_OK\"}. Do not use tools.",
                                  {"task": "native_direct_audit_runtime_preflight"})
    except Exception as exc:
        problem = getattr(exc, "execution", None)
    raw = scoped.call_receipts[-1] if getattr(scoped, "call_receipts", None) else problem
    execution = safe_execution(raw)
    success = (isinstance(result, NativeProbe) and result.reply == PROBE_REPLY and execution
               and execution["status"] == "success" and execution["answer_present"] is True
               and execution["final_output"] == {"reply": PROBE_REPLY})
    return {"status": "success" if success else "failed", "attempts": 1, "execution": execution,
            "reason": None if success else ((execution or {}).get("failure") or {}).get("category", "native_runtime_probe_failed")}


def preflight(manifest=None, *, output=None, probe=None, probe_native=False):
    native = (probe or native_preflight)()
    result = {"schema_version": 1, "checked_at": now(), "status": "not_started", "reason": "manifest_not_provided",
              "planned_cases": EXPECTED_CASES, "selected_cases": 0, "research_attempts": 0, "probe_attempts": 0,
              "native": native, "runtime_probe": None}
    if manifest is not None:
        try:
            selection = load_manifest(manifest)
            result.update(selected_cases=len(selection["cases"]), manifest_sha256=selection["manifest_sha256"],
                          run_kind=selection["run_kind"])
            if selection["run_kind"] != "native_live":
                result.update(status="blocked_non_native", reason="fixture_or_replay_is_not_native")
            elif native["status"] != "ready_local_checks":
                result.update(status="blocked_native_access", reason=native.get("reason"))
            else:
                result.update(status="ready_local_checks", reason="runtime_probe_required")
        except AuditInputError as exc:
            result.update(status="blocked_manifest", reason=str(exc))
    if probe_native and result["status"] not in ("blocked_manifest", "blocked_non_native"):
        if native["status"] != "ready_local_checks":
            result.update(status="blocked_native_access", reason=native.get("reason"))
        else:
            runtime = probe_native_runtime()
            result.update(runtime_probe=runtime, probe_attempts=runtime["attempts"])
            if runtime["status"] != "success":
                result.update(status="blocked_native_access", reason=runtime["reason"])
            elif manifest is not None:
                result.update(status="ready", reason=None)
    if output is not None:
        if result["runtime_probe"] is not None:
            record_probe(output, result["runtime_probe"])
        put(Path(output) / "preflight.json", result)
    return result


def safe_execution(value):
    """Retain only the explicitly public final and bounded receipt metadata."""
    if not isinstance(value, dict):
        return None
    final = None
    if isinstance(value.get("final_output"), dict):
        if value["final_output"] == {"reply": PROBE_REPLY}:
            final = {"reply": PROBE_REPLY}
        else:
            try:
                final = briefs.DirectBrief.model_validate(value["final_output"]).model_dump(mode="json")
            except ValueError:
                pass
    def number(x):
        return x if type(x) is int and x >= 0 else None
    def label(x):
        return x if isinstance(x, str) and MODEL.fullmatch(x) else None
    usage = value.get("usage") if isinstance(value.get("usage"), dict) else {}
    web = value.get("web") if isinstance(value.get("web"), dict) else {}
    failure = value.get("failure") if isinstance(value.get("failure"), dict) else {}
    version = VERSION.search(value.get("cli_version") or "") if isinstance(value.get("cli_version"), str) else None
    categories = set(codex_receipts.FAILURES)
    stated = value.get("self_reported") if isinstance(value.get("self_reported"), dict) else {}
    return {
        "schema_version": 1, "status": value.get("status") if value.get("status") in ("success", "failed") else "unknown",
        "requested_model": label(value.get("requested_model")), "observed_model": label(value.get("observed_model")),
        "cli_version": version[0] if version else None, "returncode": value.get("returncode") if type(value.get("returncode")) is int else None,
        "answer_present": value.get("answer_present") if type(value.get("answer_present")) is bool else None,
        "usage": {k: number(usage.get(k)) for k in ("input_tokens", "cached_input_tokens", "output_tokens")},
        "self_reported": {k: number(stated.get(k)) for k in ("searches", "opens")},
        "web": {"enabled": web.get("enabled") is True, "trace_status": label(web.get("trace_status")),
                "observed_searches": number(web.get("observed_searches")), "observed_opens": number(web.get("observed_opens")),
                "urls": [url for url in web.get("urls", []) if public_url(url)] if isinstance(web.get("urls"), list) else []},
        "final_output": final,
        "failure": {"category": failure["category"] if failure.get("category") in categories else "generation_failed"} if failure else None,
    }


def run(manifest=None, *, output=DEFAULT_OUTPUT, probe=None, adapter=None):
    output = Path(output)
    check = preflight(manifest, probe=probe)
    state_path = output / "run.json"
    if manifest is None:
        if not state_path.exists():
            put(state_path, {"schema_version": 1, "status": "not_started", "run_kind": None, "cases": [],
                             "manifest_sha256": None, "preflight": check, "created_at": now()})
        return summarize(output=output)
    if check["status"] == "blocked_manifest":
        return {"status": "blocked_manifest", "reason": check["reason"], "gate": None, "model_calls": 0}
    selection = load_manifest(manifest)
    code = current_code_hashes()
    previous = read(state_path) if state_path.exists() else None
    if previous and (previous.get("manifest_sha256") is not None or previous.get("cases")):
        state = previous
        if state.get("manifest_sha256") != selection["manifest_sha256"]:
            raise AuditInputError("output_belongs_to_a_different_manifest")
        if state.get("code_sha256") != code:
            raise AuditInputError("product_or_protocol_changed_since_run_started")
    else:
        state = {"schema_version": 1, "status": check["status"], "run_kind": selection["run_kind"],
                 "created_at": now(), "manifest_sha256": selection["manifest_sha256"], "selection": selection,
                 "manifest_file": str(Path(manifest).resolve()), "code_sha256": code,
                 "cases": [{"case_id": c["case_id"], "status": "not_started", "attempts": []} for c in selection["cases"]]}
    if state["cases"] and all(r["status"] not in ("not_started", "running") for r in state["cases"]):
        return summarize(output=output)
    frozen_settings = state.get("native_settings")
    if frozen_settings is not None and frozen_settings.get("requested_model") != check["native"].get("requested_model"):
        raise AuditInputError("native_settings_changed_since_run_started")
    if frozen_settings is None and any(r.get("attempts") for r in state["cases"]):
        raise AuditInputError("native_settings_missing_from_existing_run")
    if check["status"] != "ready_local_checks":
        state["preflight"] = check
        state["status"] = check["status"]
        put(output / "preflight.json", check)
        put(state_path, state)
        return summarize(output=output)
    try:
        engine = adapter if adapter is not None else adapters.configured_adapter()
    except (ValueError, adapters.AdapterError):
        state["status"] = "blocked_configuration"
        put(state_path, state)
        return summarize(output=output)
    if (not isinstance(engine, adapters.Codex) or not nonempty(getattr(engine, "model", None))
            or (check["native"].get("requested_model") is not None and engine.model != check["native"]["requested_model"])):
        state["status"] = "blocked_non_native"
        put(state_path, state)
        return summarize(output=output)
    settings = native_settings(engine, check["native"])
    if frozen_settings is not None and frozen_settings != settings:
        raise AuditInputError("native_settings_changed_since_run_started")
    state["native_settings"] = settings
    state["preflight"] = check
    put(state_path, state)
    runtime = probe_native_runtime(engine)
    record_probe(output, runtime)
    check.update(runtime_probe=runtime, probe_attempts=runtime["attempts"])
    if runtime["status"] != "success":
        check.update(status="blocked_native_access", reason=runtime["reason"])
        state["status"] = "blocked_native_access"
        put(output / "preflight.json", check)
        put(state_path, state)
        return summarize(output=output)
    check.update(status="ready", reason=None)
    put(output / "preflight.json", check)
    for case, row in zip(selection["cases"], state["cases"], strict=True):
        if case["case_id"] != row["case_id"]:
            raise AuditInputError("case_order_changed")
        if row["status"] == "running":
            row["status"] = "interrupted"
            state["status"] = "generation_incomplete"
            put(state_path, state)
            break  # An interrupted call may have answered; never redraw it automatically.
        if row["status"] != "not_started":
            continue
        for attempt in (1, 2):
            row["status"] = "running"
            entry = {"attempt": attempt, "status": "running", "started_at": now(), "execution": None}
            row["attempts"].append(entry)
            state["status"] = "running"
            put(state_path, state)
            try:
                answer = briefs.write(case["request"], engine)
                receipt = safe_execution(answer.get("execution"))
                final = {k: answer[k] for k in briefs.DirectBrief.model_fields}
                # Validate the projection; do not preserve debug, auth, private reasoning, or raw traces.
                final = briefs.DirectBrief.model_validate(final).model_dump(mode="json")
                product = {**final, **{k: answer[k] for k in ("official", "doubts", "version") if k in answer}}
                path = output / "answers" / (case["case_id"] + ".json")
                put(path, product)
                row.update(answer_file=str(path.relative_to(output)), answer_sha256=digest(path))
                entry.update(status="completed", execution=receipt, finished_at=now())
                row["status"] = "completed" if (receipt and receipt["status"] == "success" and receipt["answer_present"] is True
                                                 and isinstance(receipt["final_output"], dict)
                                                 and nonempty(receipt["final_output"].get("brief"))) else "unverified_execution"
                break
            except Exception as exc:
                receipt = safe_execution(getattr(exc, "execution", None))
                entry.update(status="failed", execution=receipt, finished_at=now(),
                             error="adapter_error" if isinstance(exc, adapters.AdapterError) else "generation_or_validation_failed")
                row["status"] = "failed"
                put(state_path, state)
                if not (attempt == 1 and receipt and receipt["answer_present"] is False):
                    break
        put(state_path, state)
        last = row["attempts"][-1].get("execution")
        if row["status"] == "failed" and (not last or last["answer_present"] is not True):
            state["status"] = "blocked_execution"
            put(state_path, state)
            break  # An unavailable backend must not consume the remaining eleven cases.
    else:
        state["status"] = "generated" if all(r["status"] == "completed" for r in state["cases"]) else "generation_incomplete"
        put(state_path, state)
    return summarize(output=output)


def audit_case(row, generated, source_ids):
    """No omitted review or outstanding finding is converted into zero errors."""
    if (row.get("status") != "complete" or row.get("answer_sha256") != generated.get("answer_sha256")
            or row.get("original_sources_checked") is not True):
        return None
    total, checked, unresolved = row.get("claims_total"), row.get("claims_checked"), row.get("unverifiable_claims")
    if not (type(total) is int and total > 0 and type(checked) is int and checked == total
            and type(unresolved) is int and unresolved == 0):
        return None
    reviews, decisions = row.get("reviewers"), row.get("adjudications")
    if not isinstance(reviews, list) or len(reviews) != 2 or not isinstance(decisions, list):
        return None
    if (any(not isinstance(r, dict) or not nonempty(r.get("id")) or r.get("status") != "complete"
            or not isinstance(r.get("finding_ids"), list) or any(not nonempty(f) for f in r["finding_ids"])
            or len(r["finding_ids"]) != len(set(r["finding_ids"])) for r in reviews)
            or reviews[0]["id"] == reviews[1]["id"]):
        return None
    proposed = {f for r in reviews for f in r["finding_ids"]}
    ids = [d.get("finding_id") for d in decisions if isinstance(d, dict)]
    if len(ids) != len(decisions) or any(not nonempty(i) for i in ids) or set(ids) != proposed or len(ids) != len(set(ids)):
        return None
    material = set()
    for d in decisions:
        if (d.get("verdict") not in ("material", "minor", "no_error")
                or not nonempty(d.get("adjudicator")) or d["adjudicator"] in {r["id"] for r in reviews}
                or not nonempty(d.get("rationale")) or not nonempty(d.get("source_location"))
                or d.get("source_id") not in source_ids):
            return None
        if d["verdict"] == "material":
            if not nonempty(d.get("root_error_id")) or not nonempty(d.get("impact")):
                return None
            material.add(d["root_error_id"])
    return len(material)


def summarize(*, output=DEFAULT_OUTPUT, audits=None):
    output = Path(output)
    state_path = output / "run.json"
    if state_path.exists():
        state = read(state_path)
    else:
        check = read(output / "preflight.json") if (output / "preflight.json").exists() else {}
        state = {"status": check.get("status", "not_started") if check.get("status", "").startswith("blocked") else "not_started",
                 "cases": [], "preflight": check}
    rows = state.get("cases", [])
    counts = Counter(r["status"] for r in rows)
    gate_preflight = state.get("preflight", {})
    probe_path = output / "runtime_probes.json"
    probe_history = read(probe_path) if probe_path.exists() else []
    native = (state.get("run_kind") == "native_live" and gate_preflight.get("native", {}).get("status") == "ready_local_checks"
              and (gate_preflight.get("runtime_probe") or {}).get("status") == "success")
    complete = []
    for row in rows:
        if not native or row["status"] != "completed" or not row.get("answer_file"):
            continue
        path = (output / row["answer_file"]).resolve()
        last = row["attempts"][-1].get("execution") if row.get("attempts") else None
        if (path.is_relative_to(output.resolve()) and path.is_file() and digest(path) == row.get("answer_sha256")
                and last and last.get("status") == "success" and last.get("answer_present") is True
                and isinstance(last.get("final_output"), dict) and nonempty(last["final_output"].get("brief"))):
            complete.append(row)
    selected_ids = [r.get("case_id") for r in state.get("selection", {}).get("cases", [])]
    generated_ids = [r.get("case_id") for r in rows]
    generation_complete = (len(rows) == EXPECTED_CASES and len(complete) == EXPECTED_CASES
                           and len(set(generated_ids)) == EXPECTED_CASES and selected_ids == generated_ids)
    summary = {"schema_version": 1, "status": state["status"], "run_kind": state.get("run_kind"),
               "planned_cases": EXPECTED_CASES, "selected_cases": len(rows), "unselected_cases": EXPECTED_CASES - len(rows),
               "native_completed": len(complete), "failed": counts["failed"], "not_started": counts["not_started"],
               "interrupted": counts["interrupted"], "unverified_execution": counts["unverified_execution"],
               "attempts": sum(len(r.get("attempts", [])) for r in rows), "generation_complete": generation_complete,
               "probe_attempts": sum(r.get("attempts", 0) for r in probe_history),
               "runtime_probe_status": (gate_preflight.get("runtime_probe") or {}).get("status", "not_started"),
               "audited_cases": 0, "audit_complete": False, "material_errors": None, "affected_cases": None,
               "gate": None, "manifest_sha256": state.get("manifest_sha256")}
    summary["frozen_code_matches"] = None
    if state.get("manifest_sha256") is not None or rows:
        try:
            current = current_code_hashes()
        except OSError:
            current = None
        summary["frozen_code_matches"] = current is not None and state.get("code_sha256") == current
        if not summary["frozen_code_matches"]:
            summary.update(status="blocked_code_protocol", stored_run_status=state["status"],
                           reason="frozen_code_or_protocol_changed_or_unavailable")
            put(output / "summary.json", summary)
            return summary
    audit_path = Path(audits) if audits is not None else output / "audits.json"
    if generation_complete:
        summary["status"] = "awaiting_audit"
        try:
            original = load_manifest(state["manifest_file"])
            if original["manifest_sha256"] != state["manifest_sha256"]:
                raise AuditInputError("manifest_changed")
        except (AuditInputError, KeyError):
            summary["status"] = "blocked_original_sources"
            put(output / "summary.json", summary)
            return summary
        if audit_path.exists():
            body = read(audit_path)
            supplied = body.get("cases", []) if isinstance(body, dict) else []
            if isinstance(body, dict) and body.get("manifest_sha256") == state.get("manifest_sha256") and isinstance(supplied, list):
                ids = [r.get("case_id") for r in supplied if isinstance(r, dict)]
                expected = {r["case_id"] for r in rows}
                if len(ids) == len(supplied) and all(nonempty(i) for i in ids) and len(ids) == len(set(ids)) and set(ids) <= expected:
                    by_id = {r["case_id"]: r for r in supplied}
                    values = []
                    for original, generated in zip(state["selection"]["cases"], rows, strict=True):
                        audited = by_id.get(original["case_id"])
                        source_ids = {s["id"] for s in original["sources"]}
                        if audited and audited.get("additional_sources"):
                            try:
                                additions = [source_ok(s, audit_path.parent) for s in audited["additional_sources"]]
                                if len({s["id"] for s in additions}) != len(additions) or any(s["id"] in source_ids for s in additions):
                                    raise AuditInputError("duplicate_audit_source_id")
                                source_ids.update(s["id"] for s in additions)
                            except (AuditInputError, TypeError):
                                continue
                        value = audit_case(audited, generated, source_ids) if audited else None
                        if value is not None:
                            values.append(value)
                    summary["audited_cases"] = len(values)
                    if len(values) == EXPECTED_CASES:
                        errors, affected = sum(values), sum(v > 0 for v in values)
                        decision = "stop_checker_expansion" if errors <= 2 else "case_specific_only" if affected < 2 else "eligible_for_16_case_design"
                        summary.update(status="audited", audit_complete=True, material_errors=errors, affected_cases=affected,
                                       gate={"decision": decision, "operational_gate_only": True})
    put(output / "summary.json", summary)
    return summary
