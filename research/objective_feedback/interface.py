"""Isolated model interface. Never retain process output outside the final answer/usage."""

import json, subprocess, tempfile, time, datetime, os
from pathlib import Path

HERE = Path(__file__).resolve().parent
RECORDS = HERE / "records"
CODES = [s + l for l in "ABCDEFGHIJKL" for s in ["+", "-"]]
NAMES = ["p", "q", "r", "s"]
TERM = {"type": "string", "enum": CODES}


def obj(props):
    return dict(
        type="object",
        properties=props,
        required=list(props),
        additionalProperties=False,
    )


SCHEMA = obj({t: obj({i: TERM for i in ("a", "b", "c")}) for t in NAMES})
OPTIONS = [
    ("gpt-6.1-terra", "low"),
    ("gpt-6.1-terra", "medium"),
    ("gpt-6.2-astra", "low"),
    ("default", "default"),
]
CAP = 80


def request(tag, model, effort, prompt, schema=SCHEMA):
    RECORDS.mkdir(exist_ok=True)
    path = RECORDS / (tag + ".json")
    if path.exists():
        r = json.loads(path.read_text())
        assert (r["model"], r["effort"], r["prompt"], r["schema"]) == (
            model,
            effort,
            prompt,
            schema,
        )
        return r
    if len(list(RECORDS.glob("*.json"))) >= CAP:
        raise RuntimeError("call limit reached")
    record = dict(
        model=model,
        effort=effort,
        prompt=prompt,
        schema=schema,
        utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        cli=subprocess.check_output(["codex", "--version"], text=True).strip(),
        status="started",
    )
    with path.open("x") as f:
        json.dump(record, f)
    with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryDirectory() as state:
        # Isolate writable CLI runtime state. Reuse existing CLI login and policy in place.
        source = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))
        for entry in (
            "config.toml",
            "auth.json",
            "requirements.toml",
            "managed_config.toml",
            "rules",
            "policy",
        ):
            if (source / entry).exists():
                (Path(state) / entry).symlink_to(source / entry)
        (Path(folder) / "schema").write_text(json.dumps(schema))
        cmd = [
            "codex",
            "exec",
            "--ephemeral",
            "--skip-git-repo-check",
            "-s",
            "read-only",
            "--disable",
            "multi_agent",
            "--disable",
            "shell_tool",
            "--disable",
            "apps",
            "--disable",
            "plugins",
            "-c",
            "project_doc_max_bytes=0",
            "-c",
            'web_search="disabled"',
            "-c",
            "mcp_servers={}",
            "--json",
            "--output-schema",
            "schema",
            "-o",
            "answer",
        ]
        cmd += ["-c", f'log_dir="{folder}"', "-c", f'sqlite_home="{folder}"']
        if model != "default":
            cmd += ["-m", model, "-c", f'model_reasoning_effort="{effort}"']
        start = time.monotonic()
        try:
            result = subprocess.run(
                cmd + ["-"],
                cwd=folder,
                env={**os.environ, "CODEX_HOME": state},
                input=prompt,
                text=True,
                capture_output=True,
                timeout=140,
            )
            events = [
                json.loads(line)
                for line in result.stdout.splitlines()
                if line.startswith("{")
            ]
            record["tool_events"] = sum(
                e.get("item", {}).get("type")
                in (
                    "command_execution",
                    "mcp_tool_call",
                    "web_search",
                    "collab_tool_call",
                    "file_change",
                )
                for e in events
            )
            if record["tool_events"]:
                raise RuntimeError("unexpected tool event")
            if result.returncode:
                detail = (result.stdout + result.stderr).lower()
                if "read-only file system" in detail:
                    detail = "read-only file system"
                record["status"] = next(
                    (
                        key
                        for key in [
                            "read-only file system",
                            "unsupported",
                            "usage limit",
                            "not supported",
                            "invalid schema",
                            "unauthorized",
                            "rate limit",
                            "not found",
                            "timed out",
                            "failed to connect",
                            "unrecognized",
                            "could not",
                        ]
                        if key in detail
                    ),
                    "service error",
                )
            else:
                record["usage"] = next(
                    e["usage"] for e in events if e["type"] == "turn.completed"
                )
                record["answer"] = json.loads((Path(folder) / "answer").read_text())
                record["status"] = "ok"
        except (
            subprocess.TimeoutExpired,
            OSError,
            ValueError,
            StopIteration,
            RuntimeError,
        ) as exc:
            record["status"] = type(exc).__name__
        record["elapsed"] = round(time.monotonic() - start, 3)
    path.write_text(
        json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n"
    )
    print(
        tag, record["status"], record.get("usage", {}).get("output_tokens"), flush=True
    )
    return record


def setup():
    for i, (model, effort) in enumerate(OPTIONS):
        record = request(
            f"setup-{i}",
            model,
            effort,
            "No tools. Format check. For p, q, r and s each return a=+A b=-B c=+C.",
        )
        if record["status"] == "ok":
            print(model, effort, flush=True)
            return model, effort
    raise RuntimeError("No working configuration")


if __name__ == "__main__":
    setup()
