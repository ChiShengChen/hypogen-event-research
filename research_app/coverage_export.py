"""Standalone print view for one analyst coverage cutoff, with no embedded scripts."""

from decimal import Decimal
from html import escape as e
from pathlib import Path

from .analyst_coverage import LABELS, PERCENT
from .analyst_export import CSP, cells, citations, safe_link
from .analyst_note import formatted

BADGE = {
    "example": "歷史回放 · 日末示範",
    "live": "實際追蹤",
    "historical_replay": "歷史回放 · 匯入資料",
}
STAGE = {"pending": "待公告", "reported": "已公布", "revised": "已修正，待公告"}
POSITION = {"inside": "區間內", "above": "高於區間", "below": "低於區間"}

STYLE = """
.track{margin:12px 0 20px;display:grid;gap:8px}
.diff{display:grid;grid-template-columns:7em 1fr 8em;align-items:center;gap:10px}
.track span{font-size:.9em;color:var(--mute)}.track b{text-align:right}
.track i{display:block;background:#e4eeea;border-radius:3px;height:14px}
.track em{display:block;height:100%;background:#9b632b;border-radius:3px}
.diff:last-child em{background:#14614d}
.stats strong{white-space:normal}
.trip{display:flex;align-items:baseline;justify-content:space-between;flex-wrap:wrap;gap:6px}
.trip span{font-size:.82rem;color:var(--green)}
td strong{color:var(--green)}
@media screen and (max-width:710px){
.diff{grid-template-columns:4em 1fr 6em;gap:5px}
.diff b{font-size:.88em}td b,td strong{grid-column:2}
}
@media print{*{print-color-adjust:exact}.track,.diff{break-inside:avoid}}
"""


def num(key, value, *, delta=False):
    if value is None:
        return "—"
    d = Decimal(value)
    if key == PERCENT:
        return formatted(d, 3, delta) + (" pp" if delta else "%")
    if key in ("diluted_eps", "basic_eps"):
        return formatted(d, 4, delta)
    return formatted(d / 10**6, 3, delta)


def time(value):
    return e(value.replace("T", " ").replace("+00:00", " UTC"))


def errors(metric):
    key = metric["metric"]
    a, b = abs(Decimal(metric["error"])), abs(Decimal(metric["updated_error"]))
    scale = max(a, b) or Decimal(1)
    bars = []
    for title, x in [("原估", a), ("修正後", b)]:
        width = format(x / scale * 100, ".4f")
        bars.append(
            f'<div class="diff"><span>{title}</span><i><em style="width:{width}%"></em></i><b>{num(key, x)}</b></div>'
        )
    return '<div class="track">' + "".join(bars) + "</div>"


def render_checks(view, refs):
    parts = ["<h2>原假說經得起新資料嗎？</h2>"]
    for angle in view["angles"]:
        parts.append(
            f"<article><b>{e(angle['title'])}</b>　{citations(angle['refs'])}<p>{e(angle['thesis'])}</p>"
        )
        parts.append(f"<p><b>原推翻條件</b>　{e(angle['falsifier'])}</p>")
        for s in angle["checks"]:
            key = s["metric"]
            sign = "&gt;" if s["op"] == "gt" else "&lt;"
            status = "反證訊號" if s["implication"] == "challenge" else "支持訊號"
            result = (
                "待資料"
                if s["triggered"] is None
                else "觸發"
                if s["triggered"]
                else "未觸發"
            )
            source = (
                citations([refs[s["period_end"]]]) if s["period_end"] in refs else ""
            )
            parts.append(
                f"<p><b>{status} · {result}</b>　{e(s['period_end'])} 的{LABELS[key]} {sign} {num(key, s['threshold'])}，實績 {num(key, s['actual'])} {source}</p>"
            )
            if s["origin"] == "from_note":
                parts.append(
                    "<small>依原稿的回升條件與當季訂單比較。即使訂單回升，仍要查在手訂單是否流失、交付是否完成驗收。</small>"
                )
            else:
                parts.append(
                    f"<small>自訂門檻登記於 {time(s['registered_at'])}</small>"
                )
        if not angle["checks"]:
            parts.append("<small>未登記可機讀的條件，保留人工覆核。</small>")
        parts.append(f"<p><b>下一步</b>　{e(angle['question'])}</p></article>")
    parts.append(
        "<small>訊號只檢查一個條件，完整因果假說仍待覆核。缺少實績時不記為反證。</small>"
    )
    return "".join(parts)


def render_quarter(q, refs):
    p = q["period_end"]
    tags = [refs[p]] if p in refs else []
    update = q["update"]
    if update:
        tags.append(refs[update["source_period"]])
    out = [
        f'<h2 class="trip">{p} <span>{STAGE[q["status"]]}　{citations(tags) if tags else ""}</span></h2>'
    ]
    if q["ambiguous"]:
        out.append("<aside>同一財季有多組指引，暫停修正。</aside>")
    if update:
        sales = " 至 ".join(num("revenue", x) for x in update["revenue_range"])
        gm = " 至 ".join(num(PERCENT, x) for x in update["gross_margin_pct_range"])
        out.append(
            f"<p>{update['available_at'][:10]} 取得公司指引，營收 {sales}，毛利率 {gm}。採兩者中點重算，沿用原季的營業費用、稅、業外及稀釋股數假設。{citations([refs[update['source_period']]])}</p>"
        )
    rows = []
    for m in q["metrics"]:
        key = m["metric"]
        pos = POSITION.get(m.get("position"), "")
        span = f"{num(key, m['low'])} – {num(key, m['high'])}" if "low" in m else "—"
        row = [LABELS[key], num(key, m["original"]), span]
        if update:
            row.append(f"<strong>{num(key, m['revised'])}</strong>")
        row.extend(
            [
                num(key, m["actual"]) + (f"<small>{pos}</small>" if pos else ""),
                num(key, m.get("error"), delta=True),
            ]
        )
        if update:
            row.append(num(key, m.get("updated_error"), delta=True))
        rows.append(row)
    out.append(
        cells(
            ["指標", "原估", "原情境範圍"]
            + (["修正"] if update else [])
            + ["實績", "原估誤差"]
            + (["修正誤差"] if update else []),
            rows,
        )
    )
    out.append(
        "<small>誤差為實績減預估。正值代表低估。區間取原稿三個情境的極值，沒有機率涵義。空白值以「—」表示。</small>"
    )
    bridges = []
    for name, field in (("原估", "attribution"), ("修正", "updated_attribution")):
        b = q[field]
        if b:
            bridges.append(
                [name]
                + [
                    num("gross_profit", b.get(k), delta=True)
                    for k in (
                        "sales_effect",
                        "margin_effect",
                        "reported_residual",
                        "gross_error",
                        "other_effect",
                        "net_error",
                    )
                ]
            )
    if bridges:
        out.append("<h3>淨利差異從哪裡來？</h3>")
        out.append(
            cells(
                [
                    "對照",
                    "營收影響",
                    "毛利率影響",
                    "揭露差額",
                    "毛利差",
                    "其他淨影響",
                    "淨利差",
                ],
                bridges,
            )
        )
        out.append(
            "<small>先固定預估毛利率計算營收影響，再用實際營收計算毛利率影響。兩項加上揭露差額等於毛利差。其他淨影響為淨利差減毛利差，包含費用、稅與業外等。這是會計拆解，無法單獨判定營運原因。</small>"
        )
    return "".join(out)


def document(view):
    css = (
        Path(__file__).with_name("analyst_print.css").read_text(encoding="utf8") + STYLE
    )
    refs = {r["period_end"]: f"R{i}" for i, r in enumerate(view["sources"], 1)}
    counts = view["summary"]
    cur = e(view["currency"])
    title = e(view["issuer"]) + " · 跨季追蹤"
    paired = [q for q in view["periods"] if "updated_error" in q["metrics"][0]]
    headline = "原估、修正與實績對照" if paired else "追蹤原稿的盈利預估"
    if counts["updated"] and not paired:
        headline = "公司更新指引，下一季預估如何改變？"
    out = [
        f"""<!DOCTYPE html><html lang="zh-Hant"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{CSP}"><title>{title} ｜ Hypogen</title>
<style>{css}</style></head><body><main><header>
<div class="mast"><b>HYPOGEN <span>/ COVERAGE</span></b><strong>{BADGE[view["mode"]]}</strong></div>
<div class="meta">{title}　·　{e(view["basis"])}　·　合併季報</div>
<h1>{headline}</h1>
<p>原稿主題　{e(view["headline"])}</p>
<p class="date">原稿第 {view["revision"]} 版　·　追蹤起點 {time(view["start"])}<br>
截至 {time(view["cutoff"])}　·　已核對 {counts["reported"]} / {len(view["periods"])} 季　·　修正後可比較 {counts["paired"]} 季</p></header>
<small>金額單位為百萬 {cur}，每股盈餘為 {cur}／股。毛利率的差異以百分點（pp）呈現。</small>"""
    ]
    if paired:
        q = paired[-1]
        rev = q["metrics"][0]
        note = (
            "縮小"
            if Decimal(rev["error_reduction"]) > 0
            else "增加"
            if Decimal(rev["error_reduction"]) < 0
            else "變動"
        )
        out.append(
            f'<div class="stats"><div>原估營收<strong>{num("revenue", rev["original"])}</strong>原稿基準情境</div>'
            f"<div>修正營收<strong>{num('revenue', rev['revised'])}</strong>公司指引中點 {citations([refs[q['update']['source_period']]])}</div>"
            f"<div>公布營收<strong>{num('revenue', rev['actual'])}</strong>{q['period_end']} {citations([refs[q['period_end']]])}</div></div>"
        )
        out.append(
            f"<h3>{q['period_end']} 的營收絕對誤差{note} {num('revenue', abs(Decimal(rev['error_reduction'])))}</h3>"
            + errors(rev)
        )
        out.append(
            "<small>修正時已取得較晚的公司指引。此處衡量新增資料對估計的影響，無法據此推論模型在相同資訊下較準。</small>"
        )
    elif not counts["reported"]:
        out.append("<aside>目前尚無可用的同季實績。保留原估，等候財報。</aside>")
    if view["mode"] != "live":
        out.append(
            "<p><small>歷史回放依公開日與取得時點重建，未在公告前實際登記。不可列為事前績效。</small></p>"
        )
    out.append(render_checks(view, refs))
    out.extend(render_quarter(q, refs) for q in view["periods"])
    if view["sources"]:
        out.append("<h2>後續公告</h2>")
    for r in view["sources"]:
        tag = refs[r["period_end"]]
        actual = r["actual"]
        out.append(
            f'<section id="{tag}"><h3><span class="ref">{tag}</span> {r["period_end"]}　{safe_link(r["source_url"])}</h3>'
            f"<p>{e(r['locator'])}</p><small>發布 {time(r['published_at'])}　·　納入 {time(r['available_at'])}</small>"
        )
        if "basic_eps" in actual and "diluted_eps" not in actual:
            out.append(
                f"<small>公告欄位為基本 EPS {e(actual['basic_eps'])}，原估採稀釋股數。兩者不直接比較。</small>"
            )
        out.append("</section>")
    out.append("<h2>原稿依據與限制</h2>")
    for s in view["note_sources"]:
        out.append(
            f'<p id="{e(s["tag"])}"><b>{e(s["tag"])}</b>　{e(s["id"])}　{safe_link(s["source"])}</p>'
        )
    for gap in view["note_gaps"]:
        out.append("<small>原稿待補　" + e(gap) + "</small>")
    out.append(
        f"<footer>原稿 {e(view['memo_id'][:12])}　／　追蹤快照 {e(view['snapshot_id'][:12])}<br>數值來自結構化轉錄，請回原始公告核對。此追蹤結果不承接原稿的覆核或核准狀態。</footer></main></body></html>"
    )
    return "".join(out)
