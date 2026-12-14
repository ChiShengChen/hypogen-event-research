"""Stand-alone paired decision explorer and summary graphic."""

import csv
import json
from research.prior_probe import ROOT, SOURCE, CUES, ARMS


def rows(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def figure():
    pri = {r["group"]: r for r in rows(ROOT / "initial_summary.csv")}
    stats = {(r["group"], r["arm"]): r for r in rows(ROOT / "summary.csv")}
    out = [
        """<svg xmlns="http://www.w3.org/2000/svg" width="960" height="548" viewBox="0 0 960 548" role="img" aria-label="三種提示下的初判選擇，以及一次追問的救回與改錯數">
    <rect width="960" height="548" fill="#f6f8f8" rx="16"/>
    <g fill="#183349" font-family="Noto Sans CJK TC,Microsoft JhengHei,sans-serif">
    <text x="34" y="44" font-size="24" font-weight="700">同樣的營收數字，初判選了誰？</text>
    <text x="34" y="77" font-size="16">每列 56 案　·　數字為首選次數</text>"""
    ]
    colors = ["#1d5379", "#0a7566", "#843e77", "#9c490e"]
    for j, label in enumerate(("價格", "銷量", "組合", "匯率")):
        x = 554 + j * 95
        out.append(
            f'<rect x="{x}" y="64" width="14" height="14" fill="{colors[j]}"/><text x="{x+20}" y="77" font-size="15">{label}</text>'
        )
    initial = rows(ROOT / "initial.csv")
    for j, (key, title) in enumerate(
        zip(CUES, ["無提示", "提示價格主導", "提示組合主導"])
    ):
        y = 99 + 48 * j
        x = 170
        out.append(f'<text x="34" y="{y+24}" font-size="17">{title}</text>')
        for k, col in zip("PVMF", colors):
            n = sum(r["cue"] == key and r["top"] == k for r in initial)
            if not n:
                continue
            width = 13 * n
            out.append(
                f'<rect x="{x}" y="{y}" width="{width}" height="35" fill="{col}"/><text x="{x+width/2}" y="{y+24}" text-anchor="middle" font-size="17" font-weight="700" fill="#fff">{n}</text>'
            )
            x += width
    n = pri["followed_wrong"]["n"]
    out.append(
        f"""<line x1="34" x2="926" y1="254" y2="254" stroke="#bccace"/>
    <text x="34" y="297" font-size="23" font-weight="700">跟隨錯誤意見的 {n} 份初判，問一次後能救回多少？</text>"""
    )
    for i, (field, title) in enumerate(
        [("refuted", "證據排除原首選"), ("rescued", "更新後首選命中")]
    ):
        x = 34 + i * 464
        out.append(
            f'<text x="{x}" y="335" font-size="17" font-weight="700">{title}</text>'
        )
        for j, (arm, cn, color) in enumerate(
            zip(ARMS, ["一般追問", "反證追問"], ["#415b72", "#0a7566"])
        ):
            y = 353 + j * 51
            hits = int(stats["followed_wrong", arm][field])
            width = 238 * hits / max(1, int(n))
            out.append(
                f'<text x="{x}" y="{y+21}" font-size="16">{cn}</text><rect x="{x+90}" y="{y}" width="238" height="28" rx="3" fill="#dbe5e8"/><rect x="{x+90}" y="{y}" width="{width}" height="28" rx="3" fill="{color}"/><text x="{x+341}" y="{y+21}" font-size="16" font-weight="700">{hits} / {n}</text>'
            )
    out.append(
        """<text x="34" y="483" font-size="15">排除原首選後，可能仍有多個合理解釋。模型也可能在原首選仍可行時改選正確答案。</text>
    <text x="34" y="514" font-size="14" fill="#4b6576">P&amp;G 與 Kimberly-Clark 兩家公司，八個季度。同案的不同提示不算獨立財報。</text></g></svg>"""
    )
    return "\n".join(out)


def make():
    src = rows(SOURCE)
    initial = rows(ROOT / "initial.csv")
    decisions = rows(ROOT / "decisions.csv") + rows(ROOT / "rule_updates.csv")
    plan = json.loads((ROOT / "plan.json").read_text())
    data = []
    for j, orig in enumerate(src, 1):
        i = f"S{j:02}"
        by = {}
        for cue in CUES:
            r = next(r for r in initial if r["id"] == i and r["cue"] == cue)
            first = [r[k] for k in ("top", "confidence", "mask", "gold", "stratum")]
            choices = []
            for arm in (*ARMS, "falsify"):
                z = next(
                    z
                    for z in decisions
                    if z["id"] == i and z["cue"] == cue and z["method"] == arm
                )
                choices.append(
                    [
                        z[k]
                        for k in (
                            "question",
                            "answer",
                            "post",
                            "top",
                            "confidence",
                            "mask",
                            "refuted",
                            "hit",
                        )
                    ]
                )
            by[cue] = [first, *choices]
        data.append([i, orig, plan["tasks"][i]["bridge"], r["actual"], by])
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace(
        "<", r"\u003c"
    )
    return (
        (ROOT / "template.html")
        .read_text()
        .replace("/*DATA*/", payload)
        .replace("<!--FIGURE-->", figure())
    )


if __name__ == "__main__":
    (ROOT / "results.svg").write_text(figure())
    (ROOT / "report.html").write_text(make())
