"""Product replay. Only pre-screened originals are sent to a separate supplement writer."""

from functools import lru_cache
import sys
from pathlib import Path
from math import ceil
from copy import deepcopy

from research_app import enrichment as plus, forecast_translation as ft, supply_research
from research_app.hypothesis_shortlist import build_shortlist
from research_app.research import build_report
from research_app.adapters import with_generation
from .design import old, replay, RAW, CASES, request, read, save, compact, digest, GENERATE_LIMIT


@lru_cache
def encoding():
    import tiktoken

    return tiktoken.get_encoding("o200k_base")


def tokens(value):
    return len(encoding().encode(compact(value), disallowed_special=()))


def allocation(packet, key, field):
    shared = {k: v for k, v in packet.items() if k != field}
    return ceil(tokens(shared) / len(packet[field])) + tokens({key: packet[field][key]})


@lru_cache
def legacy_cost(key):
    calls = [(old.generation(s), old.load(s)[key]) for s in old.SIDES]
    calls.append((old.review_input(), old.load("review")[key]))
    return sum(allocation(p, key, "inputs") + tokens({key: r}) for p, r in calls)


class Stages(replay.Replay):
    def __init__(self, key, expected, answer):
        super().__init__(key, old.review_input()["inputs"][key])
        self.expected, self.answer = expected, answer

    def _generate(self, schema, instruction, data):
        if schema is supply_research.SupplyBatch:
            assert instruction == supply_research.PROMPT and data == self.expected
            return schema.model_validate(self.answer)
        return super()._generate(schema, instruction, data)


@lru_cache
def sources():
    return {tag: (request(tag), read(RAW / f"{tag}.json")) for tag in ("g0", "g1", "g2")}


@lru_cache
def base(key, version):
    i = CASES.index(key)
    code = "g0" if version == "v12" else ("g1" if i < 3 else "g2")
    p, raw = sources()[code]
    raw = raw[key]
    out = tokens({key: raw})
    counts = dict(
        input=allocation(p, key, "inputs" if code == "g0" else "data"),
        output=out,
        historical=0 if code == "g0" else legacy_cost(key),
    )
    if out > 2400 or sum(counts.values()) > GENERATE_LIMIT:
        return None, counts, "over_budget"
    if code == "g0":
        assert set(raw) == set(old.SIDES)
        rep, _, _ = replay.earlier(key, "v12", {s: old.response(key, r) for s, r in raw.items()})
        rep["adapter"] = {"prompt_version": 12}
        rep["hypothesis_shortlist"] = build_shortlist(rep)
        ft.attach(rep)
    else:
        engine = with_generation(Stages(key, p["data"][key], raw), "v20")
        event = old.event_for(key).model_copy(update={"economic_selection": True, "perspective_count": 2})
        rep = build_report(event, engine)
    return rep, counts, None


def supplement_input(rep):
    return plus.packet(rep) if rep else {"cards": []}


def tasks(group):
    out = {}
    for i, key in enumerate(CASES):
        for j, version in enumerate(("v12", "v20")):
            if (i + j) % 2 != group:
                continue
            rep, counts, reason = base(key, version)
            data = supplement_input(rep)
            print(key, version, counts, reason, len(data["cards"]))
            if data["cards"]:
                out[key] = data
    return dict(
        instruction=plus.PROMPT,
        format="每案各自獨立，回覆一個 JSON 物件，以案號為鍵，每個值符合 schema。",
        schema=plus.EnrichmentBatch.model_json_schema(),
        data=out,
    )


class Fixed:
    def __init__(self, expected, answer):
        self.expected, self.answer = expected, answer

    def _generate(self, schema, instruction, data):
        assert data == self.expected and schema == plus.EnrichmentBatch and instruction == plus.PROMPT
        return schema.model_validate(self.answer)


def enriched(key, version, data, answer, reason=None):
    original, counts, error = base(key, version)
    if not original or not data["cards"]:
        return original, original
    rep = deepcopy(original)
    if reason:
        rep["v21"] = dict(plus.audit(data, plus.EnrichmentBatch(items=[]), reason), calls=1)
        plus.refresh(rep)
    else:
        plus.attach(rep, Fixed(data, answer))
    assert plus.packet(original) == plus.packet(rep) == data
    return original, rep


if __name__ == "__main__":
    for n in range(2):
        save(Path(sys.argv[1]) / f"s{n}.json", tasks(n))
