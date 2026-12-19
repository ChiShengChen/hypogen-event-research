"""Script-free, printable analyst notes. All stored prose is untrusted plain text."""

from html import escape
from pathlib import Path
from urllib.parse import urlsplit

STATUS = {
    "draft": "草稿 · 待覆核",
    "reviewed": "已覆核 · 待核准",
    "approved_internal": "僅限內部使用 · 已核准",
    "changes_requested": "退回修改",
}
CSP = (
    "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"
)
BASIS = {
    "replay_day_end": "歷史日末回放",
    "recorded": "已記錄",
    "search_observed": "搜尋取得",
    "vendor_point_in_time": "供應商時點資料",
}


def safe_link(source):
    try:
        url = urlsplit(source)
        if (
            url.scheme in ("https", "http")
            and url.hostname
            and not url.username
            and not url.password
            and not any(c.isspace() or c in "\\\x00" for c in source)
        ):
            return f'<a href="{escape(source)}" target="_blank" rel="noopener noreferrer">{escape(url.hostname)} ↗</a>'
    except ValueError:
        pass
    return escape(source)


def citations(refs):
    return (
        " ".join(f'<a class="ref" href="#{escape(k)}">{escape(k)}</a>' for k in refs)
        or '<b class="missing">[UNSOURCED]</b>'
    )


def cells(headers, rows):
    header = "".join("<th scope=col>" + escape(k) + "</th>" for k in headers)
    body = "".join(
        "<tr>"
        + "".join(
            f'<td data-title="{escape(k)}">{v}</td>'
            for k, v in zip(headers, row, strict=True)
        )
        + "</tr>"
        for row in rows
    )
    return f"<table><thead><tr>{header}</tr></thead><tbody>{body}</tbody></table>"


def document(record):
    n = record["memo"]
    css = Path(__file__).with_name("analyst_print.css").read_text(encoding="utf8")
    e = escape
    status = STATUS[record["status"]]
    cutoff = n["as_of"].replace("T", " ").replace("+00:00", " UTC")
    sources = {s["tag"]: s for s in n["sources"]}
    out = [
        f"""<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<title>{e(n["issuer"])} · {e(n["focus"])} ｜ Hypogen</title><style>{css}</style></head>
<body><main><header><div class="mast"><b>HYPOGEN <span>/ RESEARCH</span></b><strong>{status}</strong></div>
<div class="meta">{e(n["issuer"])}　／　{e(n["focus"])}　／　{e(n["mode"])}</div>
<h1>{e(n["headline"])}</h1>
<p class="date">資料截止 {e(cutoff)}　·　{e(n["horizon"])}　·　報告第 {n["report_revision"]} 版</p></header>"""
    ]
    if n["observed"] or n["metrics"]:
        out.append('<div class="stats">')
        if n["observed"]:
            x = n["observed"][0]
            out.append(
                f"<div>{e(x['metric'])}相對{e(x['prior'])}中點<strong>{e(x['delta'])}</strong>{e(x['period'])} {citations(x['refs'])}</div>"
            )
        for x in n["metrics"][:2]:
            out.append(
                f"<div>{e(x['label'])}<strong>{e(x['value'])}</strong>{citations(x['refs'])}</div>"
            )
        out.append("</div>")

    def heading(title):
        out.append(f"<h2>{title}</h2>")

    def paragraph(title, text, refs=None):
        if text:
            out.append(
                f"<p><b>{title}</b>　{e(text)}"
                + (" " + citations(refs) if refs is not None else "")
                + "</p>"
            )

    paragraph("研究輸入 · 待核", n["event"])
    if n["gaps"]:
        out.append(
            "<aside><b>待補資料</b>"
            + "".join(
                f'<p><span class="missing">[UNSOURCED]</span> {e(g)}</p>'
                for g in n["gaps"]
            )
            + "</aside>"
        )
    if n.get("context"):
        paragraph(
            "事件背景", "以下段落供核對事件，尚無法證實後續傳導假說。", n["context"]
        )
    heading("研究判斷與反證")
    for x in n["angles"]:
        out.append(f"<article><h3>{e(x['title'])} {citations(x['refs'])}</h3>")
        paragraph("推論", x["thesis"])
        paragraph("競爭解釋", x["rival"])
        paragraph("推翻條件", x["falsifier"])
        paragraph("追蹤指標", x["watch"])
        paragraph("核對重點", x["question"])
        paragraph("引用片段", x.get("anchor"), x["refs"])
        out.append("</article>")
    if n["edges"]:
        heading("供應關係與產品範圍")
        out.append(
            cells(
                ["關係方向", "產品範圍", "來源"],
                [
                    [e(x["path"]), e(x["scope"]), citations(x["refs"])]
                    for x in n["edges"]
                ],
            )
        )
        out.append(
            "<small>僅列有引文的關係。訂單移轉、供應份額及認列時點仍須分別查證。</small>"
        )
    if n["observed"]:
        heading("實績與預期差異")
        out.append(
            cells(
                ["期間與指標", "事前基準", "事件數字", "中點差額", "來源"],
                [
                    [
                        e(x["period"])
                        + " · "
                        + e(x["metric"])
                        + "<small>"
                        + e(x["scope"])
                        + "</small>",
                        e(x["before"]) + "<small>" + e(x["prior"]) + "</small>",
                        e(x["after"]) + "<small>" + e(x["current"]) + "</small>",
                        e(x["delta"]) + "<small>" + e(x["relation"]) + "</small>",
                        citations(x["refs"]),
                    ]
                    for x in n["observed"]
                ],
            )
        )
        out.append(
            "<small>中點差額按事件數字中點減去事前基準中點計算。整段區間分離才列為高於或低於。金額採原幣，毛利率變動以百分點表示。</small>"
        )
    if n["metrics"]:
        heading("揭露數字試算")
        out.append(
            cells(
                ["指標", "計算式", "結果", "來源"],
                [
                    [
                        e(x["label"]),
                        e(x["formula"]),
                        e(x["value"]),
                        citations(x["refs"]),
                    ]
                    for x in n["metrics"]
                ],
            )
        )
    if n["scenarios"]:
        heading("盈利情境試算")
        out.append(
            "<small>本版模型假設。每股盈餘變化相對該季原始財務基準。引文支援輸入資料，試算結果由模型計算。</small>"
        )
        for period in dict.fromkeys(x["period"] for x in n["scenarios"]):
            group = [x for x in n["scenarios"] if x["period"] == period]
            out.append(
                f"<h3>{e(period)} · {e(group[0]['currency'])} · {e(group[0]['basis'])}</h3>"
            )
            out.append(
                cells(
                    ["情境", "營收", "毛利率", "營業利益", "EPS", "Δ EPS", "輸入"],
                    [
                        [
                            e(x[k])
                            for k in (
                                "scenario",
                                "revenue",
                                "margin",
                                "income",
                                "eps",
                                "change",
                            )
                        ]
                        + [citations(x["refs"])]
                        for x in group
                    ],
                )
            )
            base = next((x for x in group if x["scenario"] == "基準"), None)
            if base and "changes" in base:
                d = base["changes"]
                paragraph(
                    "基準情境的損益變動",
                    f"相對原始基準，營收 {d['revenue']}，毛利 {d['gross_profit']}。"
                    f"營業費用變動 {d['opex']}，扣除後營業利益變動 {d['operating_income']} {base['currency']}。",
                    base["refs"],
                )
            reasons = list(
                dict.fromkeys(
                    [group[0]["method"]]
                    + [x["rationale"] for x in group if x["rationale"]]
                )
            )
            out.append("<small>" + e(" ".join(reasons)) + "</small>")
    if sources:
        heading("查核索引")
        out.append(
            "<small>點選來源代號可定位段落。摘要應回查原文，引用對應不保證推論成立。</small>"
        )
        for tag, x in sources.items():
            kind = "摘錄" if x["text_format"] == "excerpt" else "摘要"
            if x["availability_basis"] == "vendor_point_in_time":
                kind = "授權資料"
            out.append(f"""<section id="{tag}"><h3><span class="ref">{tag}</span> {safe_link(x["source"])} · {kind}</h3>
            <p>{e(x["quote"])}</p><small>{e(x["id"])}　·　{BASIS.get(x["availability_basis"], "時點待核")}<br>
            發布 {e(x["published_at"])}　·　取得 {e(x["obtained_at"])}</small></section>""")
    out.append(f"""<footer>Hypogen · {status}　／　{e(n["author"] or "未具名作者")}　／　{e(record["memo_id"][:12])}
    <br>本稿供內部查證。程式依本版輸入重算，仍須人工核實引文的語意、會計口徑與模型假設。</footer></main></body></html>""")
    return "\n".join(out)
