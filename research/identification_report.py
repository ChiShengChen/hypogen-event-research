"""Make a portable, script-free Traditional Chinese report from verified study outputs."""

from __future__ import annotations

import argparse
import csv
from datetime import date
from html import escape
from pathlib import Path

from research.identification import ARMS, INPUTS, STANCES, cases
from research.identification_audit import RESULTS, audit, read

LABELS = {"bull": "多方", "base": "基準", "bear": "空方", "wait": "觀望"}
ARROWS = {"up": "↑", "flat": "→", "down": "↓"}
MATCH = {
    "first": "首選相符",
    "second": "次選相符",
    "neither": "兩條都排除",
    "unavailable": "無法區分",
    "pending": "未決",
}
CSS = """
*{box-sizing:border-box}body{margin:0;background:#f5f4ef;color:#172f39;font:16px/1.65 system-ui,sans-serif}
main{width:min(1180px,94vw);margin:0 auto 5rem}header{border-bottom:2px solid #142f39;padding:3rem 0 2rem}
nav{display:flex;gap:1.3rem;flex-wrap:wrap}h1,h2,h3,p{margin:0 0 .6em}
h1{font-size:clamp(1.8rem,4vw,3.1rem);line-height:1.28;letter-spacing:-.025em}
h2{margin:1.7rem 0 .8rem}h3{font-size:1.1rem}
.k{font-size:.78rem;font-weight:750;letter-spacing:.13em;color:#126657;margin-bottom:.8rem}
a{color:#0d6159;text-decoration-thickness:1px;text-underline-offset:4px}
.small,small{font-size:.9rem;color:#475d66}strong{font-weight:720}
.overflow{overflow:auto;margin-bottom:.7rem}table{border-collapse:collapse;width:100%;white-space:nowrap;font-variant-numeric:tabular-nums}
th,td{text-align:right;border-bottom:1px solid #ccd9d7;padding:.68rem .72rem}
th:first-child,td:first-child{text-align:left}th{font-size:.86rem;background:#183743;color:white}
td{background:white}tr:nth-child(even) td{background:#e5f1ec}details{background:white;margin:.6rem 0;border:1px solid #d7dfdc;border-radius:6px}
details[open]{padding:0 1rem 1rem}summary{cursor:pointer;padding:.9rem 1rem;font-weight:650}
details[open]>summary{padding:.9rem 0}summary:focus-visible{outline:3px solid #bb5933}
.summary{display:inline-grid;vertical-align:middle;grid-template-columns:1.1fr .85fr 1.1fr 1.1fr;align-items:center;width:96%;gap:.6rem}
.summary i{font-style:normal;font-size:.8rem;font-weight:550;color:#54646b}
.sig{font-size:1.15rem;letter-spacing:.15em;font-weight:bold}.first{color:#066953}.second{color:#245e96}
.neither{color:#aa391b}.unavailable{color:#6d6356}.compare{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:1.2rem}
article{background:#f5f7f6;border-left:3px solid #769b97;padding:1rem;overflow-wrap:anywhere}
article p{font-size:.96rem}article+article{border-color:#117369}hr{border:0;border-top:1px solid #cedbd6;margin:1rem 0}
@media(max-width:750px){.compare{grid-template-columns:1fr}.summary{grid-template-columns:1fr 1fr;width:91%}header{padding:1.5rem 0}article{padding:.7rem}}
@media print{details{break-inside:avoid}body{background:white}nav{display:none}}
"""


def arrows(values):
    return "".join(ARROWS[v] for v in values) if values else "未決"


def result_label(r):
    return f'<span class="{r["match"]}">{MATCH[r["match"]]}</span>'


def answer_html(ans, check, name, stance):
    parts = [f"<article><h3>{name}</h3>"]
    fc = ans["forecast"]
    parts.append(f'<p>低／中／高機率　{fc["below"]}% ／ {fc["within"]}% ／ {fc["above"]}%</p>')
    parts.append(
        '<p class="small">兩次都認可的評審　'
        + ("、".join(j for j in ("Sol", "Astra") if check[j]) or "無")
        + "</p>"
    )
    for i, p in enumerate(ans[stance]["paths"]):
        sig = arrows((p["A"], p["B"]))
        parts.append(f'<hr><strong>{i+1}　<span class="sig">{sig}</span>　主項 {p["focus"]}</strong>')
        for k, t in [
            ("condition", "假設"),
            ("mechanism", "傳導"),
            ("overturn", "反證"),
            ("confound", "混淆"),
        ]:
            parts.append(f"<p><small>{t}　</small>{escape(p[k])}</p>")
        parts.append("<small>引用摘要　" + escape(p["quote"]) + "</small>")
    if gap := ans[stance]["gap"]:
        parts.append(f"<p><small>缺口　{escape(gap)}</small></p>")
    return "".join(parts) + "</article>"


def cohort(root, as_of, joint):
    method = "共同變動" if joint else "競爭解釋"
    title = "02　共同變動補測" if joint else "01　競爭解釋"
    summary = audit(root, INPUTS, RESULTS, as_of, joint=joint)
    folder = root / as_of.isoformat()
    with (folder / "events.csv").open() as stream:
        events = {(r["issuer"], r["method"]): r for r in csv.DictReader(stream)}
    with (folder / "ballots.csv").open() as stream:
        ballots = list(csv.DictReader(stream))
    data = read(folder / "outcomes.json")
    answers = read(root / "answers.json")
    verified = read(root / "checked.json")
    names = {"direct": "直接回答", "contrast": method, "tie": "平手"}
    h = [f'<section id="{root.name}"><h2>{title}</h2>']
    if joint:
        h.append(
            "<p>看到第一輪實績後，重用這八家公司。兩組均補入相同的敏感度試算，另開會話重新生成和盲評。</p>"
        )
    h.append(
        '<div class="overflow"><table><tr><th>方法</th><th>可區分</th><th>雙評審通過</th><th>營收首選</th><th>分項首選¹</th><th>兩者同中</th><th>RPS ↓</th></tr>'
    )
    for arm in ARMS:
        r = summary["methods"][arm]
        h.append(
            f'<tr><td>{names[arm]}</td><td>{r["structural"]}/{summary["slots"]}</td><td>{r["strict"]}/{summary["slots"]}</td><td>{r["top_credit"]:.1%}</td><td>{r["preselected_first"]}/{r["signature_n"]}</td><td>{r["joint_credit"]:.1%}</td><td>{r["rps"]:.4f}</td></tr>'
        )
    h.append(
        '</table></div><p class="small">¹ 給定實際營收立場，檢查當初排第一的兩項業務方向是否都對。兩者同中還須猜對合併立場，最高機率並列均分。</p>'
    )
    for j, v in summary["preference"].items():
        h.append(
            f'<strong>{j}</strong>　{v.get("contrast",0)} 勝　{v.get("tie",0)} 平　{v.get("direct",0)} 負　　　'
        )
    h.append(
        '<p class="small">下方每列依序為公司、實際立場與兩項讀數、直接回答、研究方法。展開查看原稿與評審的換位理由。</p>'
    )
    for c in cases():
        key = c.issuer
        o = data[key]
        if o["status"] != "resolved":
            raise ValueError("this combined report requires all eight reported outcomes")
        s = o["stance"]
        h.append(
            f'<details><summary><span class="summary"><span>{key}</span><span>{LABELS[s]}　<span class="sig">{arrows(o["signature"])}</span></span>'
        )
        for arm in ARMS:
            h.append(f"<span><i>{names[arm]}　</i>{result_label(events[key,arm])}</span>")
        h.append("</span></summary>")
        h.append(
            f'<p><a href="{escape(c.prior_source)}">上年 Q2</a>　<a href="{escape(c.source)}">截點 {c.cutoff}</a>　<a href="{escape(o["source"])}">實績 {o["reported"]}</a></p>'
        )
        h.append(
            '<div class="overflow"><table><tr><th>項目</th><th>參照額</th><th>公布額</th><th>偏差貢獻（百分點）</th></tr>'
        )
        values = (o["A"], o["B"], o["total"] - o["A"] - o["B"], o["total"])
        for name, ref, val, d in zip(
            ("A · " + c.A, "B · " + c.B, "其他", "合併"),
            [*o["reference"], sum(o["reference"])],
            values,
            [*o["contributions_pp"], o["total_pp"]],
        ):
            h.append(
                f"<tr><td>{escape(name)}</td><td>{ref:,.2f}</td><td>{val:,.2f}</td><td>{d:+.3f}</td></tr>"
            )
        h.append("</table></div>")
        for k, t in c.notes.items():
            h.append(f"<p><small>{k}　{escape(t)}</small></p>")
        for stance in (s, *(z for z in STANCES if z != s)):
            h.append(
                f'<details><summary>{LABELS[stance]}　{"實際落點" if s==stance else "未計命中"}</summary><div class="compare">'
            )
            for arm in ARMS:
                h.append(answer_html(answers[key][arm], verified[key][arm][stance], names[arm], stance))
            h.append("</div></details>")
        for r in ballots:
            if r["issuer"] == key:
                h.append(f'<details><summary>{r["judge"]}　{names[r["winner"]]}</summary>')
                left = names[r["left_first"]]
                right = names[next(k for k in ARMS if k != r["left_first"])]
                for label, l, rt, why in (
                    ("初評", left, right, r["reason"]),
                    ("換位", right, left, r["swap_reason"]),
                ):
                    h.append(f"<small>{label}　左為{l}，右為{rt}</small><p>{escape(why)}</p>")
                h.append("</details>")
        h.append("</details>")
    return "".join(h) + "</section>"


def numeric_section(folder, as_of):
    from research.identification_diagnostics import diagnose

    stats = diagnose(folder, as_of.isoformat())["joint"]["contrast"]
    with (folder / "magnitude.csv").open() as f:
        rows = list(csv.DictReader(f))
    n = len(rows)
    total = lambda key: sum(r[key] == "True" for r in rows)
    units = {
        "millions": "百萬美元",
        "growth_pp": "年增率變化（百分點）",
        "contribution_pp": "合併貢獻（百分點）",
    }
    fmt = {"above": "＞", "below": "＜", "equal": "＝", "inside": "±"}
    h = [
        '<section id="audit"><h2>03　分項方向對了，幅度也對嗎？</h2>',
        f'<p>補測中，給定實際合併立場，研究組分項首選方向符合 {total("signature_matches")}/{n} 案。再檢查原稿給的兩個數字條件，剩 {total("both_magnitudes")}/{n} 案。若連「其他業務等於參照」也逐字要求，剩 {total("including_other_equal")}/{n} 案。</p>',
        '<p class="small">事後人工轉錄首選的必要條件，再用未四捨五入的數字比較。表內實績皆為相對參照的偏差。± 表示絕對值不超過該數。</p>',
        '<div class="overflow"><table><tr><th>公司</th><th>單位</th><th>A 條件</th><th>A 實績</th><th>B 條件</th><th>B 實績</th><th>方向</th><th>幅度</th></tr>',
    ]
    for r in rows:
        row = [r["issuer"], units[r["unit"]]]
        for k in ("A", "B"):
            row.extend((fmt[r["rule"]] + r["threshold_" + k], f'{float(r["actual_"+k]):+.3f}'))
        row.extend("相符" if r[k] == "True" else "未達" for k in ("signature_matches", "both_magnitudes"))
        h.append("<tr>" + "".join("<td>" + escape(v) + "</td>" for v in row) + "</tr>")
    h.append(
        f'</table></div><p>把首選的整套分項方向重新分派給八家公司，全部 {stats["permutations"]:,} 種排列平均符合 {stats["mean_hits"]:.3f} 案。這是查核公司配對的事後對照，資料已用來修改方法。</p></section>'
    )
    return "".join(h)


def build(folder, target, as_of):
    html = f"""<!doctype html><html lang="zh-Hant"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Hypogen · 八家公司財報對帳</title><style>{CSS}</style>
<main id="top"><header><div class="k">HYPOGEN　／　FY 2025　　Q1 → Q2</div>
<h1>兩條假說，哪條符合財報？</h1>
<p>同一事件，兩組各提出四個立場。先用公布的合併營收確定落點，再核對該立場下兩條假說。兩條都可能被排除。</p>
<p class="small">箭頭依次代表業務 A 和 B。延續各自上一季的年增率當作參照，對上年同期合併營收的偏差貢獻超過 +0.25 百分點為 ↑，低於 −0.25 為 ↓，其餘為 →。合併門檻為正負 1 個百分點。金額均以百萬美元計。相符只代表收入模式，無法確認原因。</p>
<nav><a href="#dual">第一輪</a><a href="#joint">同批補測</a><a href="#audit">幅度核對</a><a href="#notes">解讀限制</a></nav></header>"""
    for k in ("dual", "joint"):
        html += cohort(folder / k, as_of, k == "joint")
    html += numeric_section(folder, as_of)
    html += '<section id="notes"><h2>解讀限制</h2><p>首選與次選沿用原始排序。「無法區分」表示兩條未通過結構檢查。空白與缺項不得補寫。盲評票只評整份答案的偏好，各立場另做內容查核。兩位評審各在兩種順序下都通過才算雙評審通過。兩輪為歷史開發測試，共用八家公司。</p><a href="#top">回頁首</a></section></main></html>'
    target.write_text(html, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--html", type=Path, required=True)
    parser.add_argument("--as-of", type=date.fromisoformat, required=True)
    args = parser.parse_args()
    build(args.root, args.html, args.as_of)
