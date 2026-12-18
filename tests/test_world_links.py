"""Local disclosure checks. Use the production report shape and archived examples."""

import json
from copy import deepcopy
from datetime import datetime
from pathlib import Path

import pytest

from research_app.research import build_context
from research_app.schema import Event
from research_app.world_links import extract, name_key

ROOT = Path(__file__).resolve().parents[1]
AS_OF = "2025-03-10T18:00:00+08:00"
CUTOFF = datetime.fromisoformat("2025-03-11T10:00:00+00:00")
QUOTE = "北辰光學向辰星設備供應鏡片。"


def report(quote=QUOTE, supplier="北辰光學", customer="辰星設備", product="鏡片"):
    return build_context(
        Event(
            event_text="私人草稿",
            research_target=customer,
            as_of=AS_OF,
            documents=[
                {
                    "id": "R",
                    "kind": "disclosure",
                    "source": "https://example.org/report",
                    "published_at": "2025-03-05T15:00:00+08:00",
                    "obtained_at": AS_OF,
                    "paragraphs": {"3": quote},
                }
            ],
            supply_edges=[
                {
                    "supplier": supplier,
                    "customer": customer,
                    "product": product,
                    "evidence_id": "R:3",
                }
            ],
        )
    )


def mention(excerpt=QUOTE, relation="supply"):
    return {
        "source": "北辰光學",
        "destination": "辰星設備",
        "product": "鏡片",
        "relation": relation,
        "evidence_id": "R:3",
        "excerpt": excerpt,
    }


def test_projection_keeps_one_exact_witness_without_prose():
    data = report(QUOTE + "本段不應帶入其他報告。")
    data["competition"] = {"industry_links": [mention()]}
    data["supply_edges"] *= 2
    original = deepcopy(data)
    assert extract(data, datetime.fromisoformat(AS_OF)) == [
        {
            "source": "北辰光學",
            "destination": "辰星設備",
            "product": "鏡片",
            "relation": "supply",
            "label": "上游採購",
            "basis": "disclosed_edge",
            "evidence_ids": ["R:3"],
            "published_at": "2025-03-05T15:00:00+08:00",
            "obtained_at": AS_OF,
        }
    ]
    assert data == original


def test_recency_tie_break_keeps_dates_paired_with_the_selected_citation():
    data = report()
    data["evidence"].append(
        {
            **data["evidence"][0],
            "id": "R:4",
            "paragraph": "4",
            "published_at": "2025-03-04T10:00:00Z",
            "obtained_at": "2025-03-09T10:00:00Z",
        }
    )
    data["supply_edges"].append({**data["supply_edges"][0], "evidence_id": "R:4"})
    [row] = extract(data, CUTOFF)
    assert row["evidence_ids"] == ["R:3"]
    assert row["published_at"] == data["evidence"][0]["published_at"]
    data["supply_edges"].reverse()
    data["evidence"].reverse()
    assert extract(data, CUTOFF) == [row]


def test_recheck_industry_excerpt_and_ignore_generated_routes():
    data = report()
    data["supply_edges"] = []
    data["auto_questions"] = {"industry": {"routes": [mention()]}}
    assert not extract(data, CUTOFF)
    data["competition"] = {"industry_links": [mention()]}
    [row] = extract(data, CUTOFF)
    assert (row["basis"], row["relation"]) == ("mention", "supply")
    data["competition"]["industry_links"][0]["excerpt"] = "不實傳言：" + QUOTE
    assert not extract(data, CUTOFF)


@pytest.mark.parametrize(
    "edit",
    [
        {"synthetic": True},
        {"synthetic": None},
        {"kind": "scenario"},
        {"kind": "unspecified"},
        {"published_at": None},
        {"obtained_at": ""},
        {"published_at": "2025-03-03"},
        {"obtained_at": "2025-03-01T15:00:00+08:00"},  # before publication
        {"obtained_at": "2025-03-10T10:00:00.000001Z"},  # after report, before read
        {"published_at": "2025-03-11T11:00:00Z"},
        {"id": "other:3"},
        {"quote": None},
    ],
)
def test_invalid_witness_is_not_recovered_from_industry_copy(edit):
    data = report()
    data["competition"] = {"industry_links": [mention()]}
    data["evidence"][0].update(edit)
    assert not extract(data, CUTOFF)


def test_ambiguous_citations_and_cutoffs_fail_closed():
    data = report()
    assert not extract({**data, "synthetic": True}, CUTOFF)
    assert not extract({**data, "kind": "scenario"}, CUTOFF)
    assert not extract(data, datetime.fromisoformat("2025-03-10T09:59:59Z"))
    assert not extract(data, CUTOFF.replace(tzinfo=None))
    data["evidence"].append({**data["evidence"][0], "kind": "scenario"})
    assert not extract(data, CUTOFF)
    data["evidence"].pop()
    data.pop("as_of")
    assert not extract(data, CUTOFF)


@pytest.mark.parametrize(
    "edit",
    [
        {"status": "unknown"},
        {"valid_from": "2025-03-10T11:00:00Z"},
        {"valid_until": CUTOFF.isoformat()},
        {"valid_until": "2025-03-12"},
        {"evidence_id": None},
        {"evidence_id": "bogus"},
        {"product": "其他料號"},
        {"supplier": "辰星設備"},
        {"basis": "role"},
    ],
)
def test_edges_are_bounded_by_validity_and_grounding(edit):
    data = report()
    data["supply_edges"][0].update(edit)
    assert not extract(data, CUTOFF)


@pytest.mark.parametrize(
    "edit",
    [
        {"valid_until": CUTOFF.isoformat()},
        {"valid_from": "2025-03-10T10:00:00.000001Z"},
        {"valid_until": "2025-03-12T00:00:00"},
        {"valid_from": "invalid"},
        {"valid_from": "2025-03-08T10:00:00Z", "valid_until": "2025-03-06T10:00:00Z"},
        {"synthetic": True},
        {"kind": "scenario"},
    ],
)
def test_invalid_edge_cannot_return_through_another_projection(edit):
    data = report()
    data["competition"] = {"industry_links": [mention()]}
    data["assessment"] = {
        "supply_chain": [
            {
                "company": "北辰光學",
                "role": "upstream",
                "status": "disclosed_relationship",
                "product_scope": "鏡片",
                "evidence_ids": ["R:3"],
            }
        ]
    }
    data["supply_edges"][0].update(edit)
    assert not extract(data, CUTOFF)
    data["supply_edges"].insert(0, report()["supply_edges"][0])
    data["supply_edges"][1]["product"] = "精密設備的鏡片"
    assert not extract(data, CUTOFF)


def test_exclusion_is_specific_to_the_parties_and_citation():
    data = report(QUOTE + "遠山光學向辰星設備供應鏡片。")
    edge = data["supply_edges"][0]
    data["competition"] = {"industry_links": [mention()]}
    edge.update(valid_from=AS_OF, valid_until=CUTOFF.isoformat())
    assert extract(data, datetime.fromisoformat(AS_OF))[0]["evidence_ids"] == ["R:3"]
    data["evidence"].append({**data["evidence"][0], "id": "R:4", "paragraph": "4", "quote": QUOTE})
    valid = report()["supply_edges"][0]
    data["supply_edges"].extend([{**valid, "supplier": "遠山光學"}, {**valid, "evidence_id": "R:4"}])
    assert {(r["source"], r["evidence_ids"][0]) for r in extract(data, CUTOFF)} == {
        ("北辰光學", "R:4"),
        ("遠山光學", "R:3"),
    }


@pytest.mark.parametrize(
    "quote",
    [
        "公司否認" + QUOTE,
        "據傳" + QUOTE,
        "北辰光學可能向辰星設備供應鏡片。",
        "辰星設備向北辰光學供應鏡片。",
        "北辰光學向辰星設備採購鏡片。",
        "北辰光學與辰星設備討論鏡片。",
        "北辰光學供應鏡片。辰星設備說明交期。",
        "北辰光學向海川製造供應鏡片，辰星設備也收到出貨通知。",
        "新北辰光學向辰星設備供應鏡片盒。",
    ],
)
def test_no_denials_partial_excerpts_wrong_direction_or_other_buyers(quote):
    data = report(quote)
    data["competition"] = {"industry_links": [mention(QUOTE.rstrip("。"))]}
    assert not extract(data, CUTOFF)


@pytest.mark.parametrize("supplier", ["上游供應商", "匿名公司", "某公司", "Supplier A", "晶圓廠"])
def test_roles_are_not_companies(supplier):
    assert not extract(report(f"{supplier}向辰星設備供應鏡片。", supplier), CUTOFF)


def test_name_matching_preserves_company_boundaries():
    assert name_key(" Ａlpha   Systems ") == name_key("alpha systems")
    assert name_key("AS. ML") != name_key("ASML")
    assert name_key("Intel") != name_key("Intel Corp")
    quote = "Innova supplies sensors to Red River."
    assert extract(report(quote, "Innova", "Red River", "sensors"), CUTOFF)
    assert not extract(report(quote, "Nova", "Red River", "sensors"), CUTOFF)
    assert not extract(report(quote, "Red River", "Innova", "sensors"), CUTOFF)
    assert not extract(report("北辰光學向辰星設備供應待查。", product="待查"), CUTOFF)


def test_only_same_clause_supports_peer_or_supply_mentions():
    quote = "北辰光學與辰星設備在鏡片市場競爭。"
    data = report(quote)
    data["competition"] = {"industry_links": [mention(quote, "peer")]}
    [row] = extract(data, CUTOFF)
    assert (row["relation"], row["basis"]) == ("peer", "mention")
    separate = "北辰光學與辰星設備討論鏡片。其他公司競爭。"
    data["evidence"][0]["quote"] = separate
    data["competition"]["industry_links"][0]["excerpt"] = separate
    assert not extract(data, CUTOFF)
    vague = "北辰光學與辰星設備共同提升鏡片競爭力。"
    data["evidence"][0]["quote"] = vague
    data["competition"]["industry_links"][0]["excerpt"] = vague
    assert not extract(data, CUTOFF)

    data = report("辰星設備向北辰光學採購鏡片。")
    data["supply_edges"] = []
    link = {
        "company": "北辰光學",
        "role": "upstream",
        "status": "disclosed_relationship",
        "product_scope": "鏡片",
        "evidence_ids": ["R:3"],
        "gap": "私人備忘",
    }
    data["assessment"] = {"supply_chain": [link]}
    [row] = extract(data, CUTOFF)
    assert (row["source"], row["destination"], row["basis"]) == ("北辰光學", "辰星設備", "mention")
    link["evidence_ids"].append("missing")
    assert not extract(data, CUTOFF)


def test_examples_only_retain_the_cited_scope_and_no_model_claims():
    event = Event.model_validate_json((ROOT / "research_app/examples/nvidia-h20.json").read_text())
    rows = extract(build_context(event), event.as_of)
    assert {(r["source"], r["product"]) for r in rows} == {
        ("Micron", "記憶體"),
        ("SK Hynix", "記憶體"),
        ("台積電", "晶圓代工"),
    }
    assert all(r["basis"] == "mention" and r["destination"] == "NVIDIA" for r in rows)
    assert "H20" not in json.dumps(rows)
    archive = json.loads((ROOT / "docs/guidance-table/scenario-draft.json").read_text())
    assert {
        (r["source"], r["destination"], r["product"], r["relation"]) for r in extract(archive, CUTOFF)
    } == {
        ("Carl Zeiss SMT", "ASML", "關鍵光學元件", "supply"),
        ("ASML", "Canon", "DUV 設備", "peer"),
        ("ASML", "Nikon", "DUV 設備", "peer"),
    }
