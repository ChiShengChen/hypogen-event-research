"""No outcome imports. Filing-day snapshots reconstructed from the original airline inputs."""
from pathlib import Path
from .records import bundled, read
from hashlib import sha256
from random import Random
import json

from research_app.schema import Event, Schema
from research_app.competing import Proposal, STANCE_LABELS
from research_app.research import build_context
from research_app import stance_evidence, token_efficiency as te
from research_app.adapters import ScenarioCodex, with_generation

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ARMS = ("native", "off", "v2", "v5", "v6", "v7", "random")
MODEL = "gpt-6.2-astra"
ISSUERS = ("AAL", "DAL", "UAL", "LUV", "JBLU", "ALK")


def digest(obj):
    return sha256(json.dumps(obj, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def save(path, obj):
    content = json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    if HERE in path.parents and path.relative_to(HERE).as_posix() in bundled():
        if read(path) != obj:
            raise ValueError(f"sealed record differs {path}")
        return
    path.parent.mkdir(exist_ok=True, parents=True)
    if path.exists():
        if path.read_text() != content:
            raise ValueError(f"sealed file differs: {path}")
    else:
        with path.open("x") as stream:
            stream.write(content)


def events():
    for year in (2024, 2025):
        records = json.loads((ROOT / f"benchmarks/airline_inputs_{year}.json").read_text())
        assert tuple(r["issuer"] for r in records[:6]) == ISSUERS
        for r in records[:6]:
            k = f'{year}-{r["issuer"]}'
            a, b, c = r["q1_prior"], r["q1"], r["q2_prior"]
            assert r["prior_source"]["reported"] < r["cutoff"] == r["q1_source"]["reported"]
            documents = []
            for name, rows in [
                ("q1", {
                    "a": f"客運需求。上年與本年第一季收益旅客英里 RPM 分別為 {a['rpm']}、{b['rpm']}。",
                    "b": f"本年第一季成本風險。合併營業費用由上年 {a['cost']} 變為 {b['cost']}。",
                    "c": f"同期比較。第一季合併營收由 {a['total']} 變為 {b['total']}，營業利益由 {a['op']} 變為 {b['op']}。",
                    "d": f"公告確認本年第一季客運收入 {b['passenger']}，上年第一季 {a['passenger']}。",
                    "e": f"第一季可售座位英里 ASM 上年 {a['asm']}，本年 {b['asm']}。",
                    "f": f"第一季燃油費用上年 {a['fuel']}，本年 {b['fuel']}。",
                    "g": f"第一季單列特殊營業費用上年 {a['special']}，本年 {b['special']}。None 表示未單列。"}),
                ("prior", {
                    "a": f"去年第二季基準。合併營收 {c['total']}，營業利益 {c['op']}，客運收入 {c['passenger']}。",
                    "b": f"上年第二季運能 ASM {c['asm']}，客運量 RPM {c['rpm']}。",
                    "c": f"上年第二季營業費用 {c['cost']}，其中燃油 {c['fuel']}。"})]:
                src = r[name + "_source"]
                day = src["reported"] + "T23:59:59Z"
                documents.append(dict(id=name, kind="disclosure", source=src["url"], published_at=day, obtained_at=day,
                                      availability_basis="replay_day_end", text_format="summary", paragraphs=rows))
            yield k, Event.model_validate(dict(
                event_text=f"{r['issuer']} 發布 {year} 年第一季報告。請分析第二季合併營收和營業利益相對上年同期的可驗證變化。金額單位百萬美元，里程單位百萬英里。使用已知數字或符號列出可查核的門檻，不猜未公布的數字。",
                as_of=r["cutoff"]+"T23:59:59Z", research_target=r["issuer"],
                research_horizon=f"{year} Q2（於當年第三季內查核第二季財報）", documents=documents, perspective_count=2))


class Direct(Schema):
    bull: Proposal
    base: Proposal
    bear: Proposal
    wait: Proposal


DIRECT = ("只根據截點前資料，以繁體中文直接提出多方、基準、空方、觀望各一條獨立的營運假說。"
          "列出必要條件、無事件基準、獲利機制、財務指標、可查驗的預測和同口徑反證。僅引用給定的證據 ID。"
          "資料不足時改填 gap，勿使用事後資訊或捏造數字。review_by 設在當年第三季末。")


def client(arm):
    engine = with_generation(ScenarioCodex(reasoning_effort="medium", call_timeout=360), "v20")
    engine.model = MODEL
    engine.identity = dict(mode="codex", model=MODEL, prompt_version=20)
    if arm not in ("native", "off"):
        engine.identity["token_efficiency"] = te.PROFILES["v3" if arm == "random" else arm]
    return engine


def packet(event):
    ctx = build_context(event)
    return {k: ctx[k] for k in ("event_text", "as_of", "target", "horizon", "evidence")}


def random_select(case, event):
    engine = client("v6")
    _, audits, _ = stance_evidence.route(packet(event), STANCE_LABELS, engine.identity, engine=engine)

    def select(data, side):
        rows = data["evidence"]
        n = len(audits[side]["included"])
        ids = set(Random(f"quality-cost-1/{case}/{side}").sample(range(len(rows)), n))
        picked = [r for i, r in enumerate(rows) if i in ids]
        return picked, dict(included=[r["id"] for r in picked], omitted=[r["id"] for i, r in enumerate(rows)
                                                                        if i not in ids])
    return select
