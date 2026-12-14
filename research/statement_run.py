"""Single-event financial scenarios: generate once, then resolve a frozen set offline."""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

from research import economic_eval as ev, statement_generation as gen, statement_paths as paths
from research import statement_bridge as bridge, statement_pairs, statement_study as study
from research.counterfactual_run import write_once

PROMPTS = {**gen.PROMPTS, "paired": statement_pairs.PROMPT, "bridge": bridge.PROMPTS["bridge"]}


def snapshot_for(data):
    return (bridge.Matched if "prior" in data else gen.Snapshot).model_validate(data)


def lock_answer(c, raw):
    if isinstance(c, bridge.Matched):
        return paths.lock(c, raw, branch_type=bridge.Branch, drivers=bridge.DRIVERS)
    return paths.lock(c, raw)


def generate(c, out, arm, model, max_calls=0, transport=ev.route):
    out = Path(out)
    if arm == "bridge" and not isinstance(c, bridge.Matched):
        raise ValueError("bridge requires the previous comparable fiscal quarter")
    spec = {
        "snapshot": c.model_dump(mode="json"),
        "arm": arm,
        "model": model,
        "prompt": PROMPTS[arm],
        "schema": bridge.schema(c) if isinstance(c, bridge.Matched) else gen.response_schema(c),
    }
    write_once(out / "input.json", spec)
    raw = study.request(
        ev.Store(out, transport=transport, max_calls=max_calls),
        "set",
        model,
        PROMPTS[arm],
        c.packet(),
        spec["schema"],
    )
    locked = lock_answer(c, raw)
    write_once(out / "locked.json", locked)
    return locked


def settle(out, now, actual=None, facts=None, period_end=None, cik=None):
    out = Path(out)
    if not (out / "locked.json").is_file():
        raise ValueError("generate and lock the forecast first")
    meta = json.loads((out / "input.json").read_text())
    c = snapshot_for(meta["snapshot"])
    frozen = generate(c, out, meta["arm"], meta["model"], max_calls=0)
    if (actual is None) == (facts is None):
        raise ValueError("pass exactly one outcome source")
    if facts is not None:
        if period_end is None or not cik:
            raise ValueError("Company Facts requires CIK and exact fiscal period end")
        actual = paths.from_companyfacts(c, facts, period_end, now, cik)
    result = paths.resolve(c, frozen, actual, now)
    write_once(out / f"resolution-{now.isoformat()}.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    g = sub.add_parser("generate")
    g.add_argument("--out", type=Path, required=True)
    g.add_argument("--snapshot", type=Path, required=True)
    g.add_argument("--arm", choices=PROMPTS, default="paired")
    g.add_argument("--backbone", choices=ev.MODELS, default="Terra")
    g.add_argument("--max-calls", type=int, choices=[0, 1], default=0)
    r = sub.add_parser("resolve")
    r.add_argument("--out", type=Path, required=True)
    r.add_argument("--now", type=date.fromisoformat, required=True)
    mode = r.add_mutually_exclusive_group(required=True)
    mode.add_argument("--actual", type=Path)
    mode.add_argument("--companyfacts", type=Path)
    r.add_argument("--cik", type=int)
    r.add_argument("--period-end", type=date.fromisoformat)
    args = parser.parse_args()
    if args.mode == "generate":
        c = snapshot_for(json.loads(args.snapshot.read_text()))
        result = generate(c, args.out, args.arm, ev.MODELS[args.backbone], args.max_calls)
    else:
        result = settle(
            args.out,
            args.now,
            paths.Actual.model_validate_json(args.actual.read_text()) if args.actual else None,
            json.loads(args.companyfacts.read_text()) if args.companyfacts else None,
            args.period_end,
            args.cik,
        )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
