"""Public execution metadata from Codex JSONL, never a copy of its raw event stream.

Only explicit usage/model fields and completed web actions are inspected. Reasoning,
messages, diagnostics, authentication data and unknown event fields are not retained.
``final_output`` is supplied separately, after the product schema has validated it.
"""
from __future__ import annotations

import json
import re
import subprocess
from urllib.parse import parse_qsl, urlsplit, urlunsplit


COUNTS = ("input_tokens", "cached_input_tokens", "output_tokens")
EVENT_TYPES = ("thread.started", "session.created", "turn.started", "turn.completed", "turn.failed", "error",
               "item.started", "item.updated", "item.completed")
ITEM_TYPES = ("agent_message", "reasoning", "web_search", "command_execution", "file_change",
              "mcp_tool_call", "todo_list", "error")
FAILURES = {
    "timeout": "Codex CLI 請求逾時。",
    "cli_not_found": "找不到本機 Codex CLI。請確認 codex 在 PATH 中。",
    "read_only_filesystem": "Codex CLI 初始化遇到唯讀檔案系統，尚未完成請求。",
    "authentication": "Codex CLI 登入狀態不可用。請檢查 codex login status。",
    "model_unavailable": "Codex CLI 無法使用指定模型。請檢查模型設定。",
    "unsupported_arguments": "Codex CLI 不接受目前的啟動參數。",
    "cli_exit": "Codex CLI 執行失敗。請檢查登入狀態與模型設定。",
    "missing_output": "Codex CLI 未產生回應檔。",
    "invalid_output": "Codex CLI 回應無法解析或不符合資料結構。",
    "io_error": "無法啟動 Codex CLI 或讀寫其暫存檔。",
    "unexpected_error": "Codex CLI 請求發生未預期錯誤。",
}


def cli_version():
    """Read the installed version without a provider call or a login probe."""
    try:
        result = subprocess.run(["codex", "--version"], capture_output=True,
                                encoding="utf-8", timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return None
    value = (result.stdout or "").strip()
    return value if result.returncode == 0 and re.fullmatch(r"codex-cli [0-9][A-Za-z0-9.+-]*", value) else None


def events(output):
    """Parse JSONL in memory. Return malformed-line count, never the rejected text."""
    if isinstance(output, bytes):
        output = output.decode("utf-8", errors="replace")
    rows, malformed = [], 0
    for line in (output or "").splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except (ValueError, TypeError):
            malformed += 1
            continue
        if isinstance(row, dict):
            rows.append(row)
        else:
            malformed += 1
    return rows, malformed


def answer_present(path, rows, malformed=0):
    """Presence only: an invalid final answer still forbids an automatic redraw."""
    uncertain = bool(malformed) or any(row.get("type") not in EVENT_TYPES for row in rows)
    for row in rows:
        item = row.get("item")
        if row.get("type") in ("item.started", "item.updated", "item.completed"):
            if not isinstance(item, dict):
                uncertain = True
                continue
            uncertain |= item.get("type") not in ITEM_TYPES
            if item.get("type") == "agent_message":
                if isinstance(item.get("text"), str) and item["text"].strip():
                    return True
                uncertain |= not isinstance(item.get("text"), str)
    try:
        if path.read_bytes().strip():
            return True
    except FileNotFoundError:
        pass
    except OSError:
        return None
    return None if uncertain else False


def failure(category):
    return {"category": category, "message": FAILURES[category]}


def exit_failure(stderr):
    """Classify locally; only the category and fixed message leave this function."""
    if isinstance(stderr, bytes):
        stderr = stderr.decode("utf-8", errors="replace")
    message = (stderr or "").lower()
    if any(term in message for term in ("read-only file system", "read-only filesystem", "erofs", "os error 30")):
        category = "read_only_filesystem"
    elif any(term in message for term in ("not logged in", "authentication", "unauthorized", "please log in")):
        category = "authentication"
    elif any(term in message for term in ("model not found", "model is not supported", "unsupported model", "model_not_found")):
        category = "model_unavailable"
    elif any(term in message for term in ("unexpected argument", "unrecognized argument", "unknown argument")):
        category = "unsupported_arguments"
    else:
        category = "cli_exit"
    return failure(category)


def _count(value):
    return value if type(value) is int and value >= 0 else None


def _usage(rows):
    turns = [row.get("usage") for row in rows if row.get("type") == "turn.completed"]
    out = {}
    for name in COUNTS:
        counts = [_count(turn.get(name)) if isinstance(turn, dict) else None for turn in turns]
        out[name] = sum(counts) if counts and all(n is not None for n in counts) else None
    return out


def _model(rows):
    models = set()
    for row in rows:
        if row.get("type") not in ("thread.started", "turn.started", "turn.completed", "session.created"):
            continue
        model = row.get("model")
        if row.get("type") == "session.created" and isinstance(row.get("session"), dict):
            model = row["session"].get("model", model)
        if isinstance(model, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}", model):
            models.add(model)
    return next(iter(models)) if len(models) == 1 else None


def _url(value):
    if not isinstance(value, str) or len(value) > 4096 or any(c.isspace() for c in value):
        return None
    try:
        parts = urlsplit(value)
        if parts.scheme not in {"http", "https"} or not parts.hostname or parts.username or parts.password:
            return None
        private = {"access_token", "id_token", "refresh_token", "api_key", "apikey", "authorization", "password",
                   "secret", "token", "signature", "sig", "x-amz-credential", "x-amz-signature",
                   "x-amz-security-token", "x-goog-credential", "x-goog-signature"}
        if any(key.lower() in private for key, _ in parse_qsl(parts.query)):
            return None
    except ValueError:
        return None
    # Fragments are not sent with the HTTP request and can carry OAuth credentials.
    # Source matching already compares the URL without a fragment.
    return urlunsplit((parts.scheme, parts.netloc, parts.path, parts.query, ""))


def web(rows, *, enabled, malformed=0):
    """Observed counts are completed action records, not model-reported totals.

    Legacy query-only records establish a search, but cannot establish the number
    of opens. An unknown action or interrupted/invalid stream makes totals unknown.
    A URL's presence is only a trace match, not proof that a cited claim is correct.
    """
    actions, urls = [], []
    unknown = any(row.get("type") not in EVENT_TYPES for row in rows)
    legacy = False
    for row in rows:
        item = row.get("item")
        if row.get("type") in ("item.started", "item.updated", "item.completed"):
            unknown |= not isinstance(item, dict) or item.get("type") not in ITEM_TYPES
        if row.get("type") != "item.completed" or not isinstance(item, dict) or item.get("type") != "web_search":
            continue
        action = item.get("action")
        if not isinstance(action, dict) and isinstance(item.get("query"), str):
            action, legacy = {"type": "search", "query": item["query"]}, True
        if not isinstance(action, dict) or action.get("type") not in ("search", "open_page", "find_in_page"):
            unknown = True
            continue
        safe = {"type": action["type"]}
        # Free-text queries may contain credentials or private supplied context.
        # Counts and explicit source URLs suffice for this public execution receipt.
        if value := _url(action.get("url")):
            safe["url"] = value
            urls.append(value)
        if isinstance(action.get("urls"), list):
            safe["urls"] = [value for url in action["urls"] if (value := _url(url))]
            urls.extend(safe["urls"])
        results = item.get("results")
        if isinstance(results, list):
            found = [value for result in results if isinstance(result, dict) and (value := _url(result.get("url")))]
            if found:
                safe["result_urls"] = found
                urls.extend(found)
        actions.append(safe)
    complete = any(row.get("type") == "turn.completed" for row in rows) and not malformed and not unknown
    countable = bool(actions) and complete
    searches = sum(row["type"] == "search" for row in actions) if countable else None
    opens = sum(row["type"] == "open_page" for row in actions) if countable and not legacy else None
    status = "not_requested" if not enabled else "unavailable" if not urls else "available" if complete and not legacy else "partial"
    return {"enabled": enabled, "trace_status": status, "observed_searches": searches,
            "observed_opens": opens, "count_basis": "completed_action_events",
            "urls": list(dict.fromkeys(urls)), "actions": actions}


def trace_urls(items):
    """Explicit URLs from search adapters, including their older untyped traces.

    This establishes only URL presence. It does not establish an action kind or
    complete counts; native execution counts still require typed JSONL events.
    """
    urls = []
    for item in items:
        if not isinstance(item, dict) or item.get("type") not in (None, "web_search"):
            continue
        action = item.get("action")
        if isinstance(action, dict):
            if action.get("type") not in (None, "search", "open_page", "find_in_page"):
                continue
            if value := _url(action.get("url")):
                urls.append(value)
            if isinstance(action.get("urls"), list):
                urls.extend(value for url in action["urls"] if (value := _url(url)))
        results = item.get("results")
        if isinstance(results, list):
            urls.extend(value for result in results if isinstance(result, dict) and (value := _url(result.get("url"))))
    return list(dict.fromkeys(urls))


def receipt(*, requested_model, version, returncode, rows, malformed, search,
            present, final_output=None, problem=None):
    reported = final_output if isinstance(final_output, dict) else {}
    return {
        "schema_version": 1, "provider": "codex", "status": "failed" if problem else "success",
        "requested_model": requested_model or None, "observed_model": _model(rows),
        "cli_version": version, "returncode": returncode, "answer_present": present,
        "usage": _usage(rows) if not malformed else dict.fromkeys(COUNTS),
        "web": web(rows, enabled=search, malformed=malformed),
        "self_reported": {"searches": _count(reported.get("searches")), "opens": _count(reported.get("opens"))},
        "final_output": final_output, "failure": problem,
    }
