"""Verify both trials, then render a compact, per-company decision ledger."""

from itertools import combinations

from .blind import require
from .design import ARMS, CODES, HERE, WRITERS, airlines, read
from .discrimination import evaluate
from .repeat import repeat
from .score import score


def mark(code, row):
    choice = row["potential"][code]
    return code + ("缺" if not choice["available"] else "✓" if choice["hit"] else "×")


def ledger(result, extra):
    out = [
        "# 每家公司選了什麼",
        "",
        "每格依序列首輪、重做。✓ 表示取得且達到 25% 門檻，× 表示取得但未達，缺表示單次查詢未取得。「可命中」列出所有公開且達門檻的項目，僅供事後診斷。評審只看首輪，並列時每人一票平分。評審欄以加號連接並列首選。",
        "",
        "[回到結論](README.md) · [原答](decisions.json) · [匿名評審選票](votes.json) · [第二輪原答](repeat.json)",
    ]
    actual = airlines("outcomes", 2025)
    for family, title, definition in [
        (
            "S",
            "虛構製造業",
            "Q 銷量，P 淨價及組合，C 零件成本，D 驗收跨季，F 固定費用及研發。",
        ),
        (
            "A",
            "航空業歷史回放",
            "Q 客運量，P 單位收益，C 燃油費用，D 非客運收入，F 非燃油費用。公司連結指向封存清單列出的第二季申報。",
        ),
    ]:
        rows = [r for r in result["cases"] if r["id"].startswith(family)]
        out += [
            "",
            f"## {title}",
            "",
            definition,
            "",
            "| 案例 | 公司 | 關閉 | 關係 | 完整 | 可命中 | 評審 1、2 |",
            "| --- | --- | --- | --- | --- | --- | --- |",
        ]
        for r in rows:
            key = r["id"]
            issuer = r["issuer"]
            if family == "A":
                url = actual[issuer]["source"]["url"]
                issuer = f"[{issuer}]({url})"
            pairs = [
                mark(r["actions"][a]["pick"], r)
                + " / "
                + mark(extra[family]["pick"][key][a], r)
                for a in ARMS
            ]
            available = "、".join(c for c in CODES if r["potential"][c]["hit"]) or "無"
            votes = "、".join(
                "＋".join(
                    ("關閉", "關係", "完整")[i]
                    for i, a in enumerate(ARMS)
                    if a in r["review"][j]
                )
                for j in ("j1", "j2")
            )
            out.append(
                "| " + " | ".join([key, issuer, *pairs, available, votes]) + " |"
            )
        writers = {
            w: [
                next(v for v in r["actions"].values() if v["writer"] == w) for r in rows
            ]
            for w in WRITERS
        }
        hits = "、".join(
            f"{w} 命中 {sum(x['hit'] for x in choices)} 案"
            for w, choices in writers.items()
        )
        agreement = "、".join(
            f"{a} 與 {b} 同選 {sum(i['pick'] == j['pick'] for i, j in zip(writers[a], writers[b], strict=True))} 案"
            for a, b in combinations(WRITERS, 2)
        )
        out += ["", f"首輪按生成工作階段拆開看，{hits}。{agreement}。"]
    return "\n".join(out) + "\n"


def verify(*, audit_tokens=False):
    result = score(audit_tokens=audit_tokens)
    require(result == read(HERE / "results.json"), "primary score mismatch")
    extra = repeat(audit_tokens=audit_tokens)
    require(extra == read(HERE / "repeat_results.json"), "repeat score mismatch")
    require(
        ledger(result, extra) == (HERE / "CASES.md").read_text(encoding="utf8"),
        "case table changed",
    )
    coding = read(HERE / "coding.json")
    require(evaluate(coding) == coding["summary"], "coding mismatch")
    for k, p in result["panels"].items():
        print(
            k,
            "off, links, full | first",
            [p["arm"][a]["hit"] for a in ARMS],
            "repeat",
            [extra[k]["counts"][a] for a in ARMS],
        )
    print(
        "156 decisions, 52 preference ballots, 156 post hoc labels and case ledger verified."
    )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--audit-tokens", action="store_true")
    verify(audit_tokens=parser.parse_args().audit_tokens)
