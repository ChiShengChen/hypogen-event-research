"""Replay the saved Hypogen responses of this run through the current source tree.

No model is called and nothing is judged. The run in this folder measured the
"new" arm at the commit that ``freeze.json`` hashes. Screening rules added after
that commit can change which saved candidate passes and which card is shown.
This script records those changes so that they are not mistaken for measured
results: a card listed here as different from the judged one was never judged.

Usage: python3 post_run_replay.py   (writes post_run_replay.json)
"""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
WORKER = HERE / "worker.py"


def read(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def source_digest():
    h = hashlib.sha256()
    for p in sorted((ROOT / "research_app").rglob("*.py")):
        h.update(str(p.relative_to(ROOT)).encode() + b"\0" + hashlib.sha256(p.read_bytes()).digest())
    return h.hexdigest()


def replay(event, raw, collected_at):
    task = {"event": {**event, "_bench_collected_at": collected_at}, "arm": "new", "mode": "replay", "raw": raw}
    p = subprocess.run([sys.executable, str(WORKER)], cwd="/tmp", input=json.dumps(task, ensure_ascii=False),
                       text=True, capture_output=True, env=dict(os.environ, PYTHONPATH=str(ROOT)), timeout=300)
    return json.loads(p.stdout)


def main():
    collected_at = read(HERE / "collection.json")["collected_at"]
    frozen = read(HERE / "freeze.json")
    rows = []
    for event in read(HERE / "events.json"):
        for arm in ("old", "new"):
            judged = read(HERE / f"{event['id']}_{arm}.json")
            now = replay(event, read(HERE / "responses" / f"{event['id']}_{arm}.json"), collected_at)
            compiled = now.get("compiled") or {}
            was = (judged.get("compiled") or {}).get("selected") or []
            row = {
                "id": event["id"], "response_from": arm,
                "measured": {"card": "card" in judged, "question": was[0]["question"] if was else None},
                "current": {"card": "card" in now,
                            "question": compiled["selected"][0]["question"] if compiled.get("selected") else None,
                            "rejected": compiled.get("rejected", []), "error": now.get("error")},
            }
            row["same_card_as_judged"] = row["measured"]["card"] and now.get("card") == judged.get("card")
            rows.append(row)
    out = {
        "note": "No model call, nothing judged. 'measured' is the arm's own tree at the frozen commit; "
                "'current' is the tree this script ran in. A different card was never shown to a judge.",
        "frozen_new_source_files": len(frozen["hashes"]["new_source"]),
        "current_research_app_digest": source_digest(),
        "rows": rows,
    }
    (HERE / "post_run_replay.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for arm in ("old", "new"):
        mine = [r for r in rows if r["response_from"] == arm]
        print(f"responses from {arm}: measured cards {sum(r['measured']['card'] for r in mine)}/12,",
              f"current tree {sum(r['current']['card'] for r in mine)}/12,",
              f"same card as judged {sum(r['same_card_as_judged'] for r in mine)}")
    for r in rows:
        if not r["same_card_as_judged"]:
            print(" ", r["id"], r["response_from"], "| measured:", r["measured"]["question"], "| current:", r["current"]["question"])


if __name__ == "__main__":
    main()
