"""Locked P2 selection trial. Rebuild public packets without loading 2025 airline outcomes."""

import json
from datetime import UTC, datetime
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
from itertools import permutations
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from research.hypogen2.memory_replay import disclosure, publish
from research_app import causal_graph, causal_model, causal_session, world_memory
from research_app.adapters import Fixture
from research_app.schema import Event
from research_app.store import Store

HERE = Path(__file__).resolve().parent
BENCH = HERE.parents[2] / "benchmarks"
ARMS = ("off", "links", "full")
WRITERS = ("x", "y", "z")
CODES = "QPCDF"
UNITS = {"S": "百萬新台幣", "A": "百萬美元"}
LABELS = {
    "S": dict(
        zip(
            CODES,
            [
                "銷量（排除交付跨季）",
                "淨售價與品項組合",
                "零件單位成本",
                "交付與驗收跨季",
                "固定費用及研發",
            ],
            strict=True,
        )
    ),
    "A": dict(
        zip(
            CODES,
            [
                "客運量（RPM）",
                "客運單位收益",
                "燃油費用",
                "非客運收入",
                "非燃油營業費用",
            ],
            strict=True,
        )
    ),
}
SEED = "hypogen-p2-dec18-v1"


def h(value):
    return sha256(
        json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode()
    ).hexdigest()


def ordering(items, purpose):
    return sorted(items, key=lambda x: h([SEED, purpose, x]))


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def airlines(kind, year):
    rows = read(BENCH / f"airline_{kind}_{year}.json")
    if len(rows) != 8 or len({r["issuer"] for r in rows}) != 8:
        raise ValueError("airline panel changed")
    return {r["issuer"]: r for r in rows}


def bridge(a, b):
    """Five additive contributions. Assign the passenger cross-term to yield."""
    x, y = (
        {
            k: Fraction(str(v))
            for k, v in r.items()
            if k in ("rpm", "passenger", "fuel", "total", "cost", "op")
        }
        for r in (a, b)
    )
    q = (y["rpm"] - x["rpm"]) * x["passenger"] / x["rpm"]
    p = y["passenger"] - x["passenger"] - q
    c = x["fuel"] - y["fuel"]
    d = y["total"] - x["total"] - (y["passenger"] - x["passenger"])
    f = x["cost"] - y["cost"] - c
    values = dict(zip(CODES, (q, p, c, d, f), strict=True))
    if abs(sum(values.values()) - (y["op"] - x["op"])) > 2:
        raise ValueError("accounting mismatch")
    return values


def public_cases():
    cases = {}
    # Strict projection: no hidden current values or missingness in a generation packet.
    for r in read(HERE / "scenarios.json"):
        sid = r["id"]
        cases[sid] = {
            k: r[k]
            for k in (
                "issuer",
                "supplier",
                "component",
                "product",
                "event",
                "past",
                "prior",
                "prior_value",
            )
        }
        cases[sid].update(old="2024-05-15", release="2024-08-15", date="2025-05-15")
    old = airlines("inputs", 2024)
    recorded = airlines("outcomes", 2024)
    for i, (issuer, r) in enumerate(airlines("inputs", 2025).items(), 1):
        a, b = old[issuer], recorded[issuer]
        if not a["cutoff"] < b["source"]["reported"] < r["cutoff"]:
            raise ValueError("historical time order")
        # The old question is frozen at Q1. Its check uses only the *previous* Q2.
        old_q1 = bridge(a["q1_prior"], a["q1"])
        code = max(CODES, key=lambda k: abs(old_q1[k]))
        delta = bridge(a["q2_prior"], b["actual"])[code]
        new_q1 = bridge(r["q1_prior"], r["q1"])
        notice = "、".join(f"{k} {float(new_q1[k]):+.1f}" for k in CODES)
        cases[f"A{i:02}"] = {
            "issuer": issuer,
            "old": a["cutoff"],
            "date": r["cutoff"],
            "release": b["source"]["reported"],
            "prior": code,
            "prior_value": round(float(delta), 5),
            "past": "前一年度第一季絕對影響最大的項目，下一季會有正貢獻嗎？",
            "event": f"某航空公司第一季營業利益年變動，按五項分解為 {notice}（百萬美元）。下一季最值得先查哪一項？",
        }
    if set(cases) != {
        f"{p}{i + 1:02}" for p, n in (("S", 18), ("A", 8)) for i in range(n)
    }:
        raise ValueError("missing case")
    return cases


def assignments():
    """Each analyst sees each event once. Complete blocks use all six permutations."""
    result = {}
    for family, n in (("S", 18), ("A", 8)):
        keys = ordering([f"{family}{i + 1:02}" for i in range(n)], family)
        perms = ordering(list(permutations(ARMS)), "arm-" + family)
        # Last two assignments use cyclic shifts so all writers are balanced to +/-1.
        perm = perms[0]
        schedule = perms * (n // 6) + [perm, perm[1:] + perm[:1]][: n % 6]
        for key, row in zip(keys, schedule, strict=True):
            result[key] = dict(zip(WRITERS, row, strict=True))
    return result


class Clock(datetime):
    """Virtual insertion time only in this test's temporary database."""

    @classmethod
    def now(cls, tz=None):
        return cls.at.astimezone(tz)


def day(d):
    return datetime.fromisoformat(d).replace(hour=23, minute=59, tzinfo=UTC)


class Previous(Fixture):
    def __init__(self, question):
        self.question = question

    def hypotheses(self, context):
        result = super().hypotheses(context)
        result.hypotheses[0].prediction = self.question
        return result


def old_report(db, family, row):
    issuer = row["issuer"]
    Clock.at = day(row["old"])
    if family == "S":
        event = disclosure(
            row["supplier"], issuer, row["component"], at=Clock.at
        ).model_copy(update={"event_text": row["past"]})
    else:
        event = Event(research_target=issuer, event_text=row["past"], as_of=Clock.at)
    metric = LABELS[family][row["prior"]]
    return publish(
        db, event, Previous(f"前次研究曾問，{metric}是否有利於該年第二季營業利益？")
    )


def record(db, family, row, report):
    card = report["forecast_translation"]["cards"][0]
    metric = LABELS[family][row["prior"]]
    unit = UNITS[family]

    def node(key, claim, check, parents=()):
        return causal_graph.Claim(
            id=key,
            parents=list(parents),
            role="alternative" if key == "other" else "main",
            claim=claim,
            mechanism=claim,
            metric=metric if key == "driver" else "合併營業利益年變動",
            unit=unit,
            check=check,
            falsifier="該項年增貢獻小於或等於零",
            rival="其餘項目可能抵銷變動",
        )

    graph = causal_graph.Graph(
        nodes=[
            node(
                "driver",
                f"{metric}對當季營業利益有正貢獻",
                f"核對同季同口徑的{metric}年變動貢獻",
            ),
            node("net", "該貢獻足以抵銷其他逆風", "檢查合併營業利益年變動", ["driver"]),
            node("other", "其他項目足以解釋利益變動", "扣除該項後重算營業利益"),
        ]
    )
    # The accounting shell only satisfies V25's schema. No EPS estimate or labels used.
    plan = causal_model.Plan(
        card_id=card["id"],
        original_sha256=causal_graph.digest(card),
        graph=graph,
        assumptions={
            n.id: {
                "prior": 0.5,
                "threshold": "0.00001",
                "rationale": "方向檢查用佔位值",
                "effects": {"opex": -1} if n.id == "net" else {},
            }
            for n in graph.nodes
        },
        tolerance=0,
        baseline={
            "key": {
                "issuer": row["issuer"],
                "period_end": "2024-06-30",
                "currency": "USD" if family == "A" else "TWD",
                "basis": "US_GAAP" if family == "A" else "IFRS",
                "scope": "consolidated",
                "duration": "quarter",
                "metric": "eps",
            },
            "revenue": 100,
            "other_after_tax": 0,
            "gross_margin": "0.4",
            "opex": 10,
            "diluted_shares": 10,
            "tax_rate": "0.2",
            "source": "僅供介面回放的虛構財務參數",
        },
    )
    rid = report["report_id"]
    key = causal_session.register(db, rid, 1, plan)["id"]
    Clock.at = day(row["release"])
    value = Decimal(str(row["prior_value"]))
    finding = causal_model.Finding(
        node_id="driver",
        value=value,
        unit=unit,
        source="模擬揭露" if family == "S" else "封存財報年差分解",
        quote=f"{metric}貢獻 {value:f} {unit}",
        note="回放單項，未判斷其餘環節",
        published_at=Clock.at,
        obtained_at=Clock.at,
    )
    causal_session.update(
        db, rid, 1, key, causal_session.Update(version=0, finding=finding)
    )


def packet(report):
    """Analyst-facing signals only. Omit dates, report IDs and absent treatments."""
    data = report.get("world_memory", {})
    hints = [q["question"] for q in data.get("leads", []) if q["kind"] == "relation"]
    for lesson in data.get("lessons", []):
        for n in lesson["checks"]:
            if n["observed"]:
                status = {"support": "支持", "contradict": "反證"}[n["status"]]
                hints.append(f"前一年第二季查核「{n['claim']}」結果為{status}。")
    return hints


def panels():
    out = {}
    with (
        TemporaryDirectory() as folder,
        patch.object(world_memory, "datetime", Clock),
        patch.object(causal_session, "datetime", Clock),
    ):
        for sid, r in public_cases().items():
            db = Store(Path(folder) / f"{sid}.sqlite")
            previous = old_report(db, sid[0], r)
            event = Event(
                event_text=r["event"],
                research_target=r["issuer"],
                as_of=day(r["date"]),
                research_horizon="本年第二季",
            )
            Clock.at = event.as_of
            base = packet(publish(db, event))
            event = event.model_copy(update={"world_memory": "replay"})
            links = packet(publish(db, event))
            Clock.at = day(r["old"])
            record(db, sid[0], r, previous)
            Clock.at = event.as_of
            full = packet(publish(db, event))
            if (
                base
                or len(links) != int(sid[0] == "S")
                or full[:-1] != links
                or len(full) != len(links) + 1
            ):
                raise ValueError(f"failed treatment check {sid}: {links} / {full}")
            visible = (
                f"{r['issuer']}銷售{r['product']}。" + r["event"]
                if sid[0] == "S"
                else r["event"]
            )
            out[sid] = {
                a: {"id": sid, "event": visible, "notes": v}
                for a, v in zip(ARMS, (base, links, full), strict=True)
            }
    return out


def packets():
    rows = panels()
    design = assignments()
    return {
        w: [rows[k][design[k][w]] for k in ordering(rows, "order-" + w)]
        for w in WRITERS
    }


def render(rows):
    return (
        "\n".join(
            json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in rows
        )
        + "\n"
    )


def lock(rows):
    files = [
        HERE / f for f in ("design.py", "PROTOCOL.md", "scenarios.json", "prompts.json")
    ] + [
        BENCH / f"airline_{t}_{y}.json"
        for t in ("inputs", "outcomes")
        for y in (2024, 2025)
    ]
    return {
        "files": {p.name: sha256(p.read_bytes()).hexdigest() for p in files},
        "packets": {w: h(v) for w, v in rows.items()},
        "assignment": h(assignments()),
        "product": "55327cbd986b99554d1710311fd94cab454ac54e",
    }


def export(folder):
    rows = packets()
    if read(HERE / "lock.json") != lock(rows):
        raise ValueError("frozen design or inputs changed")
    folder.mkdir(exist_ok=True, parents=True)
    prompts = read(HERE / "prompts.json")
    for w, v in rows.items():
        (folder / f"{w}.txt").write_text(
            prompts["common"] + "\n" + prompts["write"] + "\n" + render(v),
            encoding="utf-8",
        )
