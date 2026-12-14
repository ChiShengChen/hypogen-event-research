"""Replay the optional review on the repository's public ASML historical draft."""

import argparse
import json
import sys
from pathlib import Path
from design import dump, sha
from infer import infer
from runner import MODELS

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from research_app.objective import review
from research_app.adapters import AdapterError


def run(path, live=False):
    snapshot = json.loads(
        (ROOT / "docs/guidance-table/scenario-draft.json").read_text()
    )
    if live and path.exists():
        raise ValueError("Choose a fresh output path")
    calls = []
    recorded = [] if live else json.loads(path.read_text())["calls"]

    def generate(cls, instruction, data):
        msg = instruction + "\n" + dump(data)
        schema = cls.model_json_schema()
        identity = dict(
            model=MODELS["astra"],
            effort="low",
            prompt_sha256=sha(msg.encode()),
            schema_sha256=sha(schema),
        )
        if live:
            resp = infer(identity["model"], msg, schema)
        else:
            rec = recorded[len(calls)]
            if identity != {k: rec[k] for k in identity}:
                raise ValueError("audit mismatch")
            resp = rec["response"]
        calls.append({**identity, "response": resp})
        if "error" in resp:
            raise AdapterError(resp["error"])
        return resp["answer"]

    result = review(snapshot, 2, generate)
    audit = dict(snapshot_digest=sha(snapshot), calls=calls, result=result)
    if live:
        path.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n")
    elif json.loads(path.read_text()) != audit:
        raise ValueError("unreproducible review")
    print(
        result["initial"],
        [(x["status"], x["after"]["objective"]) for x in result["trace"]],
    )
    return audit


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--live", action="store_true")
    cli.add_argument("--out", type=Path, default=HERE / "results/asml.json")
    opts = cli.parse_args()
    run(opts.out, opts.live)
