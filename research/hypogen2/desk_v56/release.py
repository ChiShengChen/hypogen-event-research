"""Export an offline report, prediction history and a stripped reproducibility kit."""

import csv
import json
import sys
from pathlib import Path

from .snapshots import ROOT, load


def build(folder, dest):
    dest.mkdir(parents=True, exist_ok=True)
    manifest = load(folder / "manifest.json")
    metadata = {
        c: {
            "group": k,
            **{f: info[f] for f in ("name", "quarterly", "monthly", "verification")},
        }
        for k, panel in manifest.items()
        for c, info in panel.items()
    }
    audit = {
        k: load(ROOT / (k + ".json"))
        for k in ("results", "strict", "ledger", "intervals")
    }
    payload = json.dumps(
        {"meta": metadata, **audit},
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    ).replace("<", "\\u003c")
    html = (ROOT / "report.template.html").read_text().replace("__DATA__", payload)
    (dest / "Hypogen-Desk-V6.html").write_text(html)
    with (
        (dest / "paired_errors.csv").open("w", encoding="utf-8-sig", newline="") as f,
        (dest / "forecasts.csv").open("w", encoding="utf-8-sig", newline="") as u,
    ):
        writer = csv.writer(f)
        writer.writerow(
            [
                "group",
                "code",
                "period",
                "known_months",
                "status",
                "share_method",
                "abs_last",
                "abs_year",
                "abs_v4",
                "abs_v6",
                "eps_disagreement",
                "prior_eps_disagreement",
                "complete_gm",
            ]
        )
        forecast = csv.writer(u)
        forecast.writerow(
            [
                "group",
                "code",
                "period",
                "known_months",
                "assumed_cutoff",
                "share_method",
                "gm_v4",
                "gm_v6",
                "eps_v4",
                "eps_v6",
                "adjusted",
                "lo4",
                "hi4",
                "lo6",
                "hi6",
            ]
        )
        for g in ("C", "D"):
            for b in range(3):
                name = g + str(b)
                rows = load(folder / (name + "-rows.json"))
                reasons = load(folder / (name + "-audit.json"))
                preds = load(folder / (name + "-frozen.json"))
                for r in preds:
                    forecast.writerow(
                        [
                            g,
                            r["code"],
                            r["period"],
                            b,
                            r["cutoff"],
                            r["method"],
                            r["gm"],
                            r["gm6"],
                            r["v4"],
                            r["v6"],
                            int(r["changed"]),
                            *(r["band_v4"] or ["", ""]),
                            *(r["band_v6"] or ["", ""]),
                        ]
                    )
                seen = {r["code"] + "-" + r["period"]: r for r in rows}
                for k, reason in sorted(reasons.items()):
                    r = seen.get(k)
                    values = [g, k[:4], k[5:], b, reason]
                    if r:
                        values.extend(
                            [
                                r["method"],
                                *[
                                    abs(r[a] - r["actual"])
                                    for a in ("last", "year", "v4", "v6")
                                ],
                                int(r["eps_conflict"]) if g == "D" else "",
                                int(r["history_conflict"]) if g == "D" else "",
                                int(r["actual_gm"] is not None),
                            ]
                        )
                    else:
                        values.extend([""] * 8)
                    writer.writerow(values)
    (dest / "source_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    )
    with (dest / "reconciliation.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "代號",
                "名稱",
                "季度",
                "季報減月報千元",
                "容差千元",
                "影響預測季",
                "單一差額預測季",
                "狀態",
                "月資料",
                "季資料",
            ]
        )
        for r in audit["ledger"]["all_gaps"]:
            writer.writerow(
                [
                    r["code"],
                    r["name"],
                    r["period"],
                    r["q_minus_months_k"],
                    r["tolerance_k"],
                    ",".join(r["affected"]),
                    ",".join(r["sole"]),
                    "未調整",
                    r["monthly_source"],
                    r["quarter_source"],
                ]
            )


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]))
