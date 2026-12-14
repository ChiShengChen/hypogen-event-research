"""Render one GitHub page per issuer and verify all historical prompt bytes. No model calls."""

import csv
import json
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
ROOT = HERE / "astra_experiment" / "records"
ARMS = {"direct": "直接生成", "contrast": "加入 Hypogen"}
LABEL = dict(ARMS, tie="平手")
STANCES = {"bull": "多方", "base": "基準", "bear": "空方", "wait": "觀望"}
SIGNS = {"up": "↑", "down": "↓", "flat": "→"}
TAGS = {"left": "左", "right": "右", "tie": "平手"}


def read(name):
    return json.loads((ROOT / (name + ".json")).read_text(encoding="utf-8"))


def write(name, sections):
    (HERE / name).write_text("\n\n".join(sections) + "\n", encoding="utf-8")


def signature(signs):
    return " ".join(SIGNS[s] for s in signs)


def mark(yes):
    return "✓" if yes else "–"


def mdrow(*cells):
    return "| " + " | ".join(str(s).replace("|", r"\|") for s in cells) + " |"


def export():
    plan, answers, votes, outcomes = map(read, ["plan", "answers", "votes", "outcomes"])
    generators = list(plan["generators"])
    judges = list(plan["judges"])
    checked = {g: read(g + "/checked") for g in generators}
    events = {
        (g, v["issuer"], v["method"]): v
        for g in generators
        for v in read(g + "/events")["rows"]
    }
    ballots = {}
    for g in generators:
        with (ROOT / g / "ballots.csv").open(encoding="utf-8", newline="") as file:
            for row in csv.DictReader(file):
                ballots[g, row["issuer"], row["judge"]] = row["winner"]
    fresh = {
        json.loads(l)["key"] for l in (ROOT / "ledger.jsonl").read_text().splitlines()
    }
    requests = {}
    (HERE / "cases").mkdir(exist_ok=True)
    for case in plan["cases"]:
        k = case["issuer"]
        o = outcomes[k]

        def call(key, prompt, payload, response):
            rec = read("calls/" + key)
            text = (
                prompt + plan["suffix"] + json.dumps(payload, ensure_ascii=False)
            ).encode("utf-8")
            if (
                response != rec["result"]
                or sha256(text).hexdigest() != rec["prompt_sha256"]
            ):
                raise ValueError(key)
            requests[key + ".txt"] = text
            source = "本輪" if key in fresh else "沿用 #89"
            return f"[{source} · {key}](../astra_experiment/records/calls/{key}.json)"

        page = [
            f"# {k} · {case['A']} ／ {case['B']}",
            "[回到總表](../README.md) · [生成與盲評提示](../instructions.md) · [逐次輸入全文](../prompts.zip?raw=1)",
            f"資料截止 {case['cutoff']}　[當期資料]({case['source']}) · [比較期資料]({case['prior_source']}) · [FY2025 Q2 財報]({o['source']})",
            f"**A · {case['A']}**　{case['notes']['A']}",
            f"**B · {case['B']}**　{case['notes']['B']}",
            f"實際合併落在**{STANCES[o['stance']]}**區，A、B 方向為 **{signature(o['signature'])}**。箭頭相對各自參照額，→ 表示落在容許區間內。條件命中先給定實際區間，再檢查預排第一條的兩項方向。",
        ]
        rows = [
            mdrow(
                "底模",
                "方法",
                "低／區間內／高",
                "RPS",
                "條件命中",
                "同時命中",
                "嚴格通過",
            ),
            "|---|---|---|---:|---:|---:|---:|",
        ]
        for g in generators:
            for m in ARMS:
                e = events[g, k, m]
                prob = " ／ ".join(
                    str(e["forecast"][z]) + "%" for z in ("below", "within", "above")
                )
                rows.append(
                    mdrow(
                        g,
                        ARMS[m],
                        prob,
                        f"{e['rps']:.5f}",
                        mark(e["first_hit"]),
                        f"{e['joint_credit']:g}",
                        f"{int(e['strict_rate']*4)}/4",
                    )
                )
        page += [
            "\n".join(rows),
            "各組依原始順序呈現。✓ 代表通過，– 代表未通過。各評審欄同時要求結構合格、兩次換位均認可機制獨立且與證據連結。評語與假說保留原文，文中的數值及因果假設可能有誤。",
        ]
        for g in generators:
            page.append(f"## {g} · 生成原文")
            for m in ARMS:
                ans = answers[g][k][m]
                receipt = call(f"{g}-{k}-{m}", plan["prompts"][m], case, ans)
                page += [f"### {ARMS[m]}", receipt]
                rows = [
                    "| 立場 | 有效條數 | 結構 | Sol | Luna | 嚴格通過 |",
                    "|---|---:|---:|---:|---:|---:|",
                ]
                for s in STANCES:
                    c = checked[g][k][m][s]
                    rows.append(
                        mdrow(
                            STANCES[s],
                            c["valid"],
                            *(mark(c[n]) for n in ("structural", *judges, "strict")),
                        )
                    )
                page.append("\n".join(rows))
                for s, label in STANCES.items():
                    page.append(f"#### {label}")
                    for i, p in enumerate(ans[s]["paths"], 1):
                        page.append(
                            f"**第 {i} 條　主因 {p['focus']}　A、B 預測 {signature((p['A'],p['B']))}**"
                        )
                        fields = [
                            ("線索", "quote"),
                            ("條件", "condition"),
                            ("機制", "mechanism"),
                            ("推翻條件", "overturn"),
                            ("其他解釋", "confound"),
                        ]
                        page.append(
                            "\n".join(
                                f"- **{label}**　{p[field]}" for label, field in fields
                            )
                        )
                    if ans[s]["gap"]:
                        page.append("**缺口說明**　" + ans[s]["gap"])
            page.append(f"## {g} · 評審原票與解盲")
            page.append(
                "下表每格依序記錄機制獨立性（distinct）與證據連結（linked）。整體偏好另行記錄。兩次未選中同一方法即計平手。"
            )
            for j in judges:
                page.append(f"### {j} 兩次合併結果　{LABEL[ballots[g,k,j]]}")
                for i in (0, 1):
                    tag = f"{g}-{k}-{j}-{i}"
                    v = votes[tag]
                    left, right = plan["order"][f"{k}-{j}"][:: -1 if i else 1]
                    data = dict(
                        case=case, left=answers[g][k][left], right=answers[g][k][right]
                    )
                    receipt = call(tag, plan["judge"], data, v)
                    choice = {"left": left, "right": right, "tie": "tie"}[v["choice"]]
                    page.append(
                        f"**第 {i+1} 票**　{receipt}　選擇 {TAGS[v['choice']]}（{LABEL[choice]}）"
                    )
                    rows = [
                        mdrow("位置", "方法", *STANCES.values()),
                        "|---|---|---|---|---|---|",
                    ]
                    for side, arm in (("left", left), ("right", right)):
                        vals = [
                            " / ".join(
                                mark(v[side][s][f]) for f in ("distinct", "linked")
                            )
                            for s in STANCES
                        ]
                        rows.append(mdrow(TAGS[side], ARMS[arm], *vals))
                    page.extend(["\n".join(rows), v["reason"]])
        write(f"cases/{k}.md", page)
    if len(requests) != 96 or {p.stem for p in (ROOT / "calls").glob("*.json")} != {
        Path(n).stem for n in requests
    }:
        raise ValueError("Incomplete request list")
    with ZipFile(HERE / "prompts.zip", "w") as z:
        manifest = "".join(
            f"{sha256(b).hexdigest()}  {n}\n" for n, b in sorted(requests.items())
        )
        for name, b in sorted(
            {**requests, "SHA256SUMS": manifest.encode("ascii")}.items()
        ):
            z.writestr(ZipInfo(name), b, compress_type=ZIP_DEFLATED)
    intro = [
        "# 本輪完整提示",
        "[回到總表](README.md) · [輸入與輸出格式](astra_experiment/records/plan.json) · [下載 96 份逐次完整輸入](prompts.zip?raw=1)",
        "下列內容按封存計畫逐字呈現。每次輸入由對應提示、共同結尾及資料 JSON 依序組成。壓縮檔逐筆由原資料重建，已與原始呼叫的 prompt_sha256 核對。逐次輸入所對應的輸出檔採相同主檔名。",
    ]
    for title, body in [
        ("直接生成", plan["prompts"]["direct"]),
        ("Hypogen 聯合劇本", plan["prompts"]["contrast"]),
        ("盲評", plan["judge"]),
        ("共同結尾", plan["suffix"]),
    ]:
        intro.extend(["## " + title, "```text\n" + body.rstrip("\n") + "\n```"])
    write("instructions.md", intro)


if __name__ == "__main__":
    export()
