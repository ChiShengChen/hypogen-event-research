"""Frozen V4 scope. Never back-allocate annual or quarterly adjustments to months."""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from research.hypogen2.analyst_v3.replay import ext_statement, period_at
from research.hypogen2.analyst_v4 import replay as v4
from research_app.analyst_numbers import share_base

from .snapshots import ROOT, digest, load


def ledger(raw, supp):
    data = v4.reconcile(raw, supp)
    summary = v4.read("results.json")["audit"]
    errors = defaultdict(list)
    flags = {}
    blocked = {}
    for c, d in sorted(data.items()):
        for i in v4.PERIODS:
            t = period_at(i)
            k = c + "-" + t
            flags[k] = []
            for j in range(i - 4, i):
                q = d["quarters"][j][0]
                m = sum(d["months"][3 * j : 3 * j + 3])
                limit = max(5000, 0.001 * m)
                if abs(q - m) <= limit:
                    continue
                key = c + "-" + period_at(j)
                flags[k].append(key)
                errors[key].append(k)
                blocked[key] = {
                    "code": c,
                    "name": d["name"],
                    "period": period_at(j),
                    "q_minus_months_k": q - m,
                    "tolerance_k": round(limit, 3),
                    "monthly_source": d["monthly_source"],
                    "quarter_source": d["earnings_source"],
                    "status": "unresolved",
                    "adjustment_k": None,
                    "checked": "2026-12-20",
                    "strict_before": False,
                    "strict_after": False,
                }
            if bool(flags[k]) != (summary[k][3] == "monthly_reconciliation"):
                raise ValueError(k)
    for key, items in errors.items():
        blocked[key].update(
            affected=items, sole=[k for k in items if len(flags[k]) == 1]
        )
    details = []
    refs = v4.read("sources.json")
    for x in load(ROOT / "references.json"):
        c = x["code"]
        t = x["period"]
        k = c + "-" + t
        j = next(i for i in range(16) if period_at(i) == t)
        d = data[c]
        m = d["months"][3 * j : 3 * j + 3]
        yr = t[:4]
        if (
            sum(d["months"][3 * j - 9 : 3 * j + 3]) != x["monthly_ytd"]
            or x["annual"] - x["nine_months"] != d["quarters"][j][0]
        ):
            raise ValueError(k)
        h = x["annual"] - x["monthly_ytd"]
        before = x["nine_months"] - sum(d["months"][3 * j - 9 : 3 * j])
        if h - before != blocked[k]["q_minus_months_k"]:
            raise ValueError("annual bridge error")
        gaps = []
        for ticket in blocked[k]["sole"]:
            i = next(i for i in v4.PERIODS if period_at(i) == ticket[5:])
            history = [ext_statement(d, u) for u in range(i - 4, i)]
            w = supp[c]["weights"][i - 5]
            if w is not None:
                if abs(history[-1].net_m / w - history[-1].eps) > 0.011:
                    raise ValueError("owner EPS mismatch")
                method = "reported"
            else:
                w, method = share_base(history)
            gaps.append(
                {
                    "target": ticket[5:],
                    "owner_rows": len(history),
                    "shares": method,
                    "shares_m": w,
                    "monthly_pass": False,
                }
            )
        details.append(
            x
            | blocked[k]
            | {
                "months_k": m,
                "three_month_k": sum(m),
                "statement_k": d["quarters"][j][0],
                "annual_gap_k": h,
                "first_9m_gap_k": before,
                "quarter_url": refs[c]["ytd"][yr + "Q3"],
                "year_url": refs[c]["ytd"][yr + "Q4"],
                "before_k": d["quarters"][j][0],
                "after_k": d["quarters"][j][0],
                "checks": gaps,
                "reason": "未查到能逐項調節的更正公告或公司附註",
            }
        )
    return {
        "focus": details,
        "all_gaps": list(blocked.values()),
        "window_counts": dict(Counter(len(v) for v in flags.values())),
        "original": dict(Counter(v[3] for v in summary.values())),
        "windows": {k: v for k, v in flags.items() if v},
    }


def steel(path):
    # EPS note. Q4 figures are full-year columns, never standalone Q4 values.
    pages = [52, 51, 52, 82, 54, 54, 57, 83, 55, 54, 55]
    preferred = [0, 13394, 0, 53575, 13394, 13394, 0, 53575, 13394, 0, 0]
    shares = [
        15414702,
        15414702,
        15411365,
        15395916,
        15257048,
        15254496,
        15249393,
        15252583,
        15249393,
        15246841,
        15241738,
    ]
    ytd = load(path / "owners.json")["2002"]["ytd"]
    q = load(path / "single_quarters.json")["2002"]
    out = []
    for i, (p, div, w) in enumerate(zip(pages, preferred, shares, strict=True)):
        t = period_at(i + 4)
        annual = t.endswith("Q4")
        owner = ytd[i] if annual or i % 4 == 0 else ytd[i] - ytd[i - 1]
        f = "fin_report" + str(int(t[:4]) - 1911) + "_" + t[-2:] + ".pdf"
        file = path / "notes" / ("2002_" + f[10:-4])
        if not file.exists():
            raise ValueError(str(file))
        basic = owner - div
        out.append(
            {
                "period": t[:4] + "FY" if annual else t,
                "owner_k": owner,
                "preferred_k": div,
                "basic_k": basic,
                "shares_k": w,
                "implied": round(basic / w, 5),
                "eps_as_in_v4": None if annual else q[i + 4][-1],
                "source": "https://www.csc.com.tw/csc/ss/fin/pdf/"
                + f
                + "#page="
                + str(p),
                "page": p,
                "sha256": digest(file),
                "verified": "2026-12-20",
                "scope": "FY" if annual else "quarter",
            }
        )
    return out


def verify_notes(path, focus, supp, quarterly):
    # Verify text at the stated PDF page as well as the downstream EPS identity.
    import subprocess

    def check(code, y, q, page, *numbers):
        f = f"{y}0{q}_{code}_AI1.pdf"
        pdf = path / "notes" / f
        page_text = subprocess.check_output(
            ["pdftotext", "-layout", "-f", str(page), "-l", str(page), str(pdf), "-"],
            stderr=subprocess.DEVNULL,
        ).decode()
        if not all(f"{v:,}" in page_text for v in numbers):
            raise ValueError((f, page, numbers))
        return {
            "filename": f,
            "page": page,
            "sha256": digest(pdf),
            "url": f"https://doc.twse.com.tw/server-java/t57sb01?step=9&kind=A&co_id={code}&filename={f}",
            "verified": "2026-12-20",
        }

    mapping = {
        "1303": (7930822, [30, 30, 30], 6, 9),
        "1904": (1108275, [29, 30, 31], 6, 8),
        "2382": (3854519, [36, 37, 39], 6, 9),
        "2912": (1039622, [36, 41, 41], 8, 12),
    }
    for item in focus:
        c = item["code"]
        y = int(item["period"][:4])
        weight, pages, q3, fy = mapping[c]
        item["fy_proof"] = check(c, y, 4, fy, item["annual"])
        item["q3_proof"] = check(c, y, 3, q3, item["nine_months"])
        for j, test in enumerate(item["checks"]):
            n = (y + 1 - 2023) * 4 + j
            owner = supp[c]["ytd"][n] - (supp[c]["ytd"][n - 1] if j else 0)
            eps = quarterly[c][n + 4][-1]
            if round(owner / weight, 2) != eps:
                raise ValueError((c, test))
            test.update(
                note=check(c, y + 1, j + 1, pages[j], owner, weight),
                owner_k=owner,
                weight_k=weight,
                basic_eps=eps,
            )


def build(path):
    p = load(path / "panel.json")
    v = load(path / "single_quarters.json")
    x = ledger(v4.checked_panel(p, v)[0], load(path / "owners.json"))
    x["steel"] = steel(path)
    proof = path / "notes" / "fpc.pdf"
    checksum = digest(proof)
    if checksum != "a4ef77b209cf333f005a1c5d20660932db0ec5988aed2be44d8540aea863d5a2":
        raise ValueError("unverified Q2 note")
    x["formosa"] = {
        "target": "2025Q3",
        "prior": "2025Q2",
        "method": "contemporaneous_report",
        "shares_m": 6365.741,
        "net_k": -6625710,
        "eps": -1.04,
        "quarter_revenue_k": 45387102,
        "verified": "2026-12-20",
        "first_visible": None,
        "source": "https://doc.twse.com.tw/server-java/t57sb01?step=9&kind=A&co_id=1301&filename=202502_1301_AI1.pdf",
        "locator": "202502_1301_AI1.pdf · p.35 · 六(十七) · 114年4月至6月",
        "sha256": checksum,
        "comparative": "https://www.fpc.com.tw/fpcwuploads/files/2026%20Q2%20FS-CH.pdf#page=37",
        "accepted": True,
    }
    base = load(path / "owners.json")
    data = v4.reconcile(v4.checked_panel(p, v)[0], base)
    q = data["1301"]["quarters"][13]
    if (q[0], q[4], q[5]) != (45387102, -6625710, -1.04) or round(
        q[4] / 6365741, 2
    ) != q[5]:
        raise ValueError("EPS note discrepancy")
    # Update only this one dated denominator in a separate copy. No comparative-only branch.
    import copy

    from .replay import old

    corrected = copy.deepcopy(base)
    if corrected["1301"]["weights"][9] is not None:
        raise ValueError("source was already present")
    corrected["1301"]["weights"][9] = x["formosa"]["shares_m"]
    extension = {}
    for b in (0, 1, 2):
        old_scores = v4.run(data, "weighted", base, b)
        new_scores = v4.run(data, "weighted", corrected, b)
        if v4.paired(new_scores) - v4.paired(old_scores) != {
            "1301-2025Q3"
        } or v4.paired(old_scores) - v4.paired(new_scores):
            raise ValueError("unexpected eligibility change")
        extension[b] = {
            "pair": v4.compare(old_scores, new_scores),
            "metrics": old.metrics(list(new_scores.values())),
        }
    verify_notes(path, x["focus"], base, v)
    x["v5"] = extension
    return x


if __name__ == "__main__":
    report = build(Path(sys.argv[1]))
    (ROOT / "ledger.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    )
    print(report["window_counts"], len(report["all_gaps"]), report["original"])
    for x in report["focus"]:
        print(x["code"], x["q_minus_months_k"], [g["shares"] for g in x["checks"]])
