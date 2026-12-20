"""Offline prediction accepts a dated archive or a history-only demo."""

import argparse
import json
from pathlib import Path

from research_app.research_selection import select

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "reasoning_r4" / "model.json"


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("select")
    s.add_argument("history", type=Path, nargs="?", default=HERE / "example.json")
    s.add_argument("--year", type=int, default=2026)
    s.add_argument("--quarter", type=int, choices=(2, 3), default=2)
    s.add_argument("--brief", action="store_true")
    s.add_argument(
        "--snapshot", type=Path, help="local uncompressed SEC Company Facts JSON"
    )
    s.add_argument("--cik", help="expected issuer identifier for --snapshot")
    for name in (
        "prepare",
        "seal2",
        "reviews",
        "ballots",
        "open2",
        "seal3",
        "open3",
        "score",
        "verify",
        "verify-raw",
    ):
        sub.add_parser(name).add_argument("root", type=Path)
    args = p.parse_args()
    if args.cmd != "select":
        from .pipeline import run

        print(run(args.root, args.cmd))
        return
    h = json.loads(args.history.read_bytes())
    fetch = None
    if args.snapshot or args.cik:
        if not args.snapshot or not args.cik:
            p.error("supply both snapshot and cik")
        from research.hypogen2.reasoning_r2.sources import extract
        from research.hypogen2.reasoning_r3.sources import cutoff, history

        from .evidence import facts, lookup

        raw = args.snapshot.read_bytes()
        rows = extract(
            raw,
            args.cik,
            until=cutoff(args.year, args.quarter),
            first_year=args.year - 2,
        )
        if history(rows, args.year, args.quarter) != h:
            raise ValueError("history does not match the supplied dated snapshot")

        def fetch(field):
            return lookup(facts(raw), rows, args.year, args.quarter, field)

    result = select(
        json.loads((HERE / "model.json").read_bytes()),
        json.loads(OLD.read_bytes()),
        h,
        args.year,
        args.quarter,
        lookup=fetch,
    )
    if args.brief:
        from research.hypogen2.reasoning_r4.brief import label

        d = result["decision"]
        print("命中版選擇「" + label(d["hit"]) + "」。")
        print("誤差版補查前選擇「" + label(d["error"]) + "」。")
        field = d["ask"]
        if field:
            option = d["options"][field]
            rival = option["counterexample"]
            source = "存貨" if field == "inventory" else "應收帳款"
            state = {
                "high": "上升超過 5 個百分點",
                "low": "下降超過 5 個百分點",
                "flat": "變動在 5 個百分點以內",
            }
            print(
                f"建議查核{source}相對營收的變化，預估價值 {option['value']:.3f} 個誤差百分點。"
            )
            print(
                f"若較上年同期{state[rival['state']]}，可能改選「{label(rival['challenger'])}」。"
            )
            status = {"missing": "未取得同口徑數值", **state}
            print(
                "查核結果為" + status[result["evidence"]["state"]]
                if result["evidence"]
                else "未提供申報快照，尚未補查。"
            )
        else:
            print("沒有補查項目超過成本門檻。")
        choice = result["selected"]
        print(
            f"目前選擇「{label(choice)}」，極端誤差估計機率 {d['scores'][choice]['tail']:.1%}。"
        )
    else:
        print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
