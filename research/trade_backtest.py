"""Paper-trading backtest of hypothesis cards (docs/experiments/trade-backtest/PLAN.md, AMENDMENT-1.md).

Each recorded hypothesis card becomes a trading plan through one more call on the backbone that wrote
it, with one shared prompt. Arm P0 gets the same prompt with no card, so a card arm against P0 asks
whether the hypothesis improves the trade. Plans run on Yahoo daily bars: entry at the first open
after the filing date, exit at fixed horizons (direction only, the primary measure) or by the plan's
own stop, target and holding period. Returns are net of 10 bp per side, raw and minus SPY.

Version 2 (AMENDMENT-1.md) also asks every plan for p_outperform, the probability that the stock beats
SPY over 20 trading days, scored on every event as Brier skill (the holdout's primary endpoint) and as a
forecast-weighted long/short. Version 2 writes to <study>-v2; dev72 v1 stays in dev72/.

    python -m research.trade_backtest tickers --study holdout     # dev72's tickers are curated
    python -m research.trade_backtest prices --study dev72
    python -m research.trade_backtest plan --study dev72 --dry-run
    python -m research.trade_backtest plan --study dev72            # arms P0, A1x, N, Nx in that order
    python -m research.trade_backtest report --study dev72
    python -m research.trade_backtest spend

dev72's events predate the backbones' training data, so its results are labelled contaminated.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import statistics
import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx

from research import economic_eval as ev
from research import economic_eval_cohort as cohort
from research_app.research import build_context

OUTPUT = Path("output/trade-backtest")
DOCS = Path("docs/experiments/trade-backtest")
PLAN_DOC = DOCS / "PLAN.md"
AMENDMENT = DOCS / "AMENDMENT-1.md"
SEALED_CODE = ("research/trade_backtest.py", str(PLAN_DOC), str(AMENDMENT), "research/economic_eval.py",
               "research/economic_eval_cohort.py")
VERSION = "v2"
STUDIES = ("dev72", "holdout")
CONTAMINATED = {"dev72": True, "holdout": False}
DIRECT = "P0"
ARMS = (DIRECT, "A1x", "N", "Nx", "A1sr")  # the order in which plans are bought
DEFAULT_ARMS = "P0,A1x,N,Nx"
CARDS = {"dev72": {"A1x": "dev72-synthesis", "N": "dev72", "Nx": "dev72-control", "A1sr": "dev72-derived"},
         "holdout": {arm: "holdout-confirm" for arm in ("A1x", "N", "Nx", "A1sr")}}
SEAL_FILES = ("run-seal.json", "derived-seal.json", "synthesis-seal.json", "control-seal.json", "confirm-seal.json")
COMPARISONS = (("A1x", DIRECT), ("N", DIRECT), ("Nx", DIRECT), ("A1sr", DIRECT), ("A1x", "N"), ("Nx", "N"))
PRIMARY = ("A1x", DIRECT)
HORIZONS = {"dev72": (5, 20, 60, 120), "holdout": (5, 20, 60)}
PRIMARY_HORIZON = {"dev72": 120, "holdout": 20}
FORECAST_HORIZON, NO_FORECAST = 20, 0.5
PRIMARY_MEASURE = f"skill_{FORECAST_HORIZON}"
COST = 0.001  # per side
BUDGET_USD, STUDY_CAP = 60.0, {"dev72": 20.0, "holdout": 60.0}
BENCHMARK = "SPY"
YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/"
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) research-client"}  # generic; nothing personal

PLAN_PROMPT = ("你是交易員。evidence 是截止日可見的原始證據；hypothesis 是研究員針對這個事件寫的首選假說，可能為空。"
               "請訂一個在截止日後第一個交易日開盤進場、標的為 target 普通股的交易計劃：\n"
               "1. direction 填 long、short 或 no_trade。依據不足以判斷股價方向時填 no_trade，這也是有效的計劃。\n"
               "2. conviction 填 1 到 3 的整數，3 最有把握；no_trade 填 0。\n"
               "3. holding_days 填 1 到 120 的交易日數；stop_loss_pct 與 take_profit_pct 填相對進場價的百分比，0 表示不設。\n"
               "4. thesis_link 說明這筆交易表達哪個預測；exit_trigger 寫會讓你提前出場的公開訊號。\n"
               "5. 只用 evidence 與 hypothesis 中的資訊，不得使用截止日之後的事件或股價。\n"
               "6. p_outperform 填 0 到 1 的機率：從進場開盤到第 20 個交易日收盤，target 普通股的報酬高於 SPY 的機率。"
               "選 no_trade 也必須填。\n")
PLAN_SCHEMA = ev._object(direction={"type": "string", "enum": ["long", "short", "no_trade"]},
                         conviction={"type": "integer"}, holding_days={"type": "integer"},
                         stop_loss_pct={"type": "number"}, take_profit_pct={"type": "number"},
                         thesis_link={"type": "string"}, exit_trigger={"type": "string"},
                         p_outperform={"type": "number"})
SIGN = {"long": 1, "short": -1}
TRADING_SYMBOL = re.compile(rb'name="dei:TradingSymbol"[^>]*>(.*?)</ix:nonNumeric>', re.S | re.I)


def _read(path: Path):
    return json.loads(path.read_text()) if path.exists() else None


def open_store(folder: Path, **options) -> ev.Store:
    """ev.Store with the plans folder it does not create itself."""
    store = ev.Store(folder, **options)
    (folder / "plans").mkdir(exist_ok=True)
    return store


# ---------------------------------------------------------------- tickers


def tickers_path(root: Path, study: str) -> Path:
    return root / DOCS / f"tickers-{study}.json"


def cover_symbol(document: bytes) -> str | None:
    """The first trading symbol tagged on an 8-K's inline XBRL cover page."""
    for match in TRADING_SYMBOL.finditer(document):
        text = html.unescape(re.sub(rb"<[^>]+>", b"", match[1]).decode("utf-8", "replace")).strip()
        if re.fullmatch(r"[A-Z][A-Z0-9.\-]{0,6}", text):
            return text
    return None


def build_tickers(events: list[dict], cache: Path) -> dict:
    found = {}
    for event in events:
        path = cache / event["source_submission"].split("/")[-1]
        symbol = cover_symbol(path.read_bytes()) if path.exists() else None
        found[event["id"]] = {"ticker": symbol, "source": "cover_page" if symbol else "none",
                              "note": event["target"] if symbol else
                              "no dei:TradingSymbol on the cover page" if path.exists() else "submission not cached"}
    return found


# ---------------------------------------------------------------- prices


@dataclass(frozen=True)
class Bar:
    day: date
    open: float  # adjusted by the day's adjusted-close / close ratio
    close: float  # adjusted close


def fetch(ticker: str, start: date, end: date, folder: Path, get=httpx.get) -> dict:
    """Daily bars from Yahoo's chart API, cached as returned."""
    stamp = lambda day: int(datetime(day.year, day.month, day.day, tzinfo=timezone.utc).timestamp())
    response = get(YAHOO + ticker.replace(".", "-"), headers=HEADERS, timeout=30,
                   params={"period1": stamp(start), "period2": stamp(end), "interval": "1d",
                           "events": "div,splits", "includeAdjustedClose": "true"})
    try:
        chart = response.json().get("chart", {})
    except ValueError:  # a throttling page instead of JSON: record it, a later --refresh retries
        chart = {"error": {"code": "not_json", "description": response.text[:200]}}
    record = {"ticker": ticker, "start": start.isoformat(), "end": end.isoformat(),
              "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "status": response.status_code, "chart": chart}
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{ticker}.json").write_text(json.dumps(record))
    return record


def bars(record: dict | None) -> list[Bar]:
    chart = (record or {}).get("chart") or {}
    if chart.get("error") or not chart.get("result"):
        return []
    result = chart["result"][0]
    quote = result["indicators"]["quote"][0]
    adjusted = ((result["indicators"].get("adjclose") or [{}])[0].get("adjclose")) or quote["close"]
    offset = result["meta"].get("gmtoffset", 0)
    found = []
    for stamp, opened, closed, adj in zip(result.get("timestamp") or [], quote["open"], quote["close"], adjusted):
        if None in (opened, closed, adj) or not closed:
            continue
        found.append(Bar(datetime.fromtimestamp(stamp + offset, timezone.utc).date(), opened * adj / closed, adj))
    return found


# ---------------------------------------------------------------- plans


def plan_prompt(row: dict, card: dict | None) -> str:
    context = build_context(ev.make_event(row))
    data = {"target": context["target"], "as_of": context["as_of"], "evidence": context["evidence"],
            "hypothesis": {field: value for field, value in card.items() if value} if card else None}
    return PLAN_PROMPT + ev.SUFFIX + json.dumps(data, ensure_ascii=False)


def check(plan: dict) -> dict:
    """The plan in its preregistered ranges; anything else fails the attempt."""
    plan = dict(plan)
    if plan["direction"] not in ("long", "short", "no_trade"):
        raise ValueError(f"direction {plan['direction']!r}")
    plan["p_outperform"] = float(plan["p_outperform"])
    if not 0 <= plan["p_outperform"] <= 1:
        raise ValueError(f"p_outperform {plan['p_outperform']}")
    if plan["direction"] == "no_trade":
        return plan | {"conviction": 0}
    plan["conviction"], plan["holding_days"] = int(plan["conviction"]), int(plan["holding_days"])
    if not 1 <= plan["conviction"] <= 3:
        raise ValueError(f"conviction {plan['conviction']}")
    if not 1 <= plan["holding_days"] <= 120:
        raise ValueError(f"holding_days {plan['holding_days']}")
    for field in ("stop_loss_pct", "take_profit_pct"):
        plan[field] = float(plan[field])
        if not 0 <= plan[field] <= 100:
            raise ValueError(f"{field} {plan[field]}")
    return plan


def card_for(cards: Path, study: str, row: dict, backbone: str, arm: str):
    """(finished, card): finished is False while the card's own job is pending."""
    record = _read(cards / CARDS[study][arm] / "cards" / f"{row['id']}-{backbone}-{arm}.json")
    return record is not None, (record or {}).get("card")


def plan_one(store: ev.Store, row: dict, backbone: str, arm: str, cards: Path, study: str) -> None:
    key = f"{row['id']}-{backbone}-{arm}"
    if store.read(f"plans/{key}.json") or store.stop.is_set():
        return
    card = None
    if arm != DIRECT:
        finished, card = card_for(cards, study, row, backbone, arm)
        if not finished:
            return
        if not card:  # the arm delivered no hypothesis: a product without one does not trade
            store.write(f"plans/{key}.json", {"plan": None, "status": "no_card", "errors": [], "attempts": 0})
            return
    plan, errors, attempt, text = None, [], 0, plan_prompt(row, card)
    for attempt in range(ev.ATTEMPTS):
        try:
            plan = check(store.call(f"{key}-plan-{attempt}", ev.MODELS[backbone], text, PLAN_SCHEMA))
            break
        except (ev.Unavailable, ev.BudgetExhausted):
            return
        except Exception as exc:
            errors.append(f"{type(exc).__name__}: {exc}"[:1000])
    store.write(f"plans/{key}.json", {"plan": plan, "status": "planned" if plan else "plan_failed",
                                      "errors": errors, "attempts": attempt + 1})


# ---------------------------------------------------------------- seal and cost


def seal(root: Path, out: Path, cards: Path, study: str, event_source: str) -> None:
    folders = sorted(set(CARDS[study].values()))
    spec = {"version": VERSION, "forecast_horizon": FORECAST_HORIZON, "no_forecast": NO_FORECAST,
            "study": study, "event_source": event_source, "arms": list(ARMS),
            "comparisons": [list(pair) for pair in COMPARISONS], "primary": list(PRIMARY),
            "horizons": list(HORIZONS[study]), "primary_horizon": PRIMARY_HORIZON[study], "cost_per_side": COST,
            "prompt_sha256": cohort.sha256(PLAN_PROMPT.encode()), "schema": PLAN_SCHEMA, "attempts": ev.ATTEMPTS,
            "budget_usd": BUDGET_USD, "study_cap_usd": STUDY_CAP[study],
            "tickers_sha256": cohort.sha256(tickers_path(root, study).read_bytes()),
            "card_seals": {folder: {name: cohort.sha256((cards / folder / name).read_bytes())
                                    for name in SEAL_FILES if (cards / folder / name).exists()} for folder in folders},
            "code": {path: cohort.sha256((root / path).read_bytes()) for path in SEALED_CODE}}
    path = out / "backtest-seal.json"
    if not path.exists():
        out.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(spec | {"sealed_at": datetime.now(timezone.utc).isoformat(timespec="seconds")},
                                   ensure_ascii=False, indent=1))
    sealed = json.loads(path.read_text())
    changed = [key for key in spec if spec[key] != sealed.get(key)]
    if changed:
        raise ValueError(f"Backtest seal mismatch in {changed}; start a new --out folder instead")


def spent(output: Path) -> dict:
    """US$ of every plan call so far, by study, over its v1 and v2 folders."""
    by_study = {}
    for study in STUDIES:
        costs = [ev.usd(record["receipt"], record["model"])
                 for folder in (output / study, output / f"{study}-{VERSION}")
                 for record in (json.loads(p.read_text()) for p in folder.glob("calls/*.json"))]
        by_study[study] = round(sum(cost for cost in costs if cost == cost), 2)
    return {"by_study": by_study, "total": round(sum(by_study.values()), 2), "budget": BUDGET_USD}


def unit_costs(cards: Path, output: Path | None = None) -> dict:
    """US$ per call on each backbone: measured plan calls when there are any, else dev72's native calls."""
    found = {}
    for backbone, model in ev.MODELS.items():
        sources = ([p for p in output.glob(f"*/calls/*-{backbone}-*-plan-[0-9].json")] if output else []) or \
            list((cards / "dev72").glob(f"calls/*-{backbone}-N-[0-9].json"))
        costs = [ev.usd(json.loads(p.read_text())["receipt"], model) for p in sources]
        costs = [cost for cost in costs if cost == cost]
        found[backbone] = statistics.mean(costs) if costs else float("nan")
    return found


def jobs_for(store: ev.Store, cards: Path, study: str, events, backbones, arm) -> list[tuple]:
    """Plans still to buy for one arm: no plan yet and, for a card arm, a delivered card."""
    jobs = []
    for row in events:
        for backbone in backbones:
            if store.read(f"plans/{row['id']}-{backbone}-{arm}.json"):
                continue
            if arm != DIRECT and not card_for(cards, study, row, backbone, arm)[1]:
                continue
            jobs.append((row, backbone))
    return jobs


def guard(output: Path, study: str, estimate: float) -> str | None:
    """PLAN.md stopping rule; returns why a step may not start, or None."""
    money = spent(output)
    if money["total"] + estimate > BUDGET_USD:
        return f"total US${money['total']:.2f} + US${estimate:.2f} would pass US${BUDGET_USD:.0f}"
    if money["by_study"][study] + estimate > STUDY_CAP[study]:
        return f"{study} US${money['by_study'][study]:.2f} + US${estimate:.2f} would pass its US${STUDY_CAP[study]:.0f} cap"
    return None


# ---------------------------------------------------------------- returns


def outcome(stock: list[Bar], market: dict, as_of: date, horizons) -> tuple[str, dict]:
    """Entry status and, per horizon, (stock return, market return) from entry open to exit close."""
    after = [bar for bar in stock if bar.day > as_of]
    if not after or after[0].day not in market:
        return "no_price", {}
    entry, base = after[0], market[after[0].day]
    found = {}
    for horizon in horizons:
        if len(after) >= horizon and after[horizon - 1].day in market:
            exit_bar = after[horizon - 1]
            found[horizon] = (exit_bar.close / entry.open - 1, market[exit_bar.day].close / base.open - 1)
    return "ok", found


def by_plan(stock: list[Bar], market: dict, as_of: date, plan: dict) -> dict | None:
    """The plan's own exit: first close at the stop or target, else the close of its last holding day."""
    after = [bar for bar in stock if bar.day > as_of]
    sign = SIGN[plan["direction"]]
    stop, target = plan["stop_loss_pct"] / 100, plan["take_profit_pct"] / 100
    for index, bar in enumerate(after[:plan["holding_days"]]):
        move = sign * (bar.close / after[0].open - 1)
        reason = ("stop" if stop and move <= -stop else "target" if target and move >= target else
                  "holding" if index == plan["holding_days"] - 1 else None)
        if reason:
            if bar.day not in market or after[0].day not in market:
                return None
            drift = market[bar.day].close / market[after[0].day].open - 1
            return {"days": index + 1, "reason": reason, "raw": move - 2 * COST, "adjusted": move - sign * drift - 2 * COST}
    return None  # not yet realised


def trades(study: str, events, store: ev.Store, prices: Path, tickers: dict, backbones, arms) -> list[dict]:
    market = {bar.day: bar for bar in bars(_read(prices / f"{BENCHMARK}.json"))}
    rows = []
    for event in events:
        ticker = tickers[event["id"]]["ticker"]
        stock = bars(_read(prices / f"{ticker}.json")) if ticker else []
        as_of = date.fromisoformat(event["date"])
        status, moves = outcome(stock, market, as_of, HORIZONS[study]) if ticker else ("untradeable", {})
        for backbone in backbones:
            for arm in arms:
                record = store.read(f"plans/{event['id']}-{backbone}-{arm}.json")
                plan = (record or {}).get("plan")
                sign = SIGN.get((plan or {}).get("direction"), 0)
                row = {"id": event["id"], "issuer": event["target"], "ticker": ticker, "status": status,
                       "backbone": backbone, "arm": arm, "plan_status": (record or {}).get("status", "pending"),
                       "direction": (plan or {}).get("direction", "no_trade" if record else None),
                       "conviction": (plan or {}).get("conviction"), "holding_days": (plan or {}).get("holding_days"),
                       "stop_loss_pct": (plan or {}).get("stop_loss_pct"),
                       "take_profit_pct": (plan or {}).get("take_profit_pct")}
                for horizon in HORIZONS[study]:
                    move = moves.get(horizon)
                    row[f"raw_{horizon}"] = None if move is None else sign * move[0] - 2 * COST * abs(sign)
                    row[f"adj_{horizon}"] = None if move is None else sign * (move[0] - move[1]) - 2 * COST * abs(sign)
                forecast = (plan or {}).get("p_outperform", NO_FORECAST)
                row["p_outperform"] = forecast if record else None
                move = moves.get(FORECAST_HORIZON)
                if move is None or not record:
                    row[PRIMARY_MEASURE] = row[f"weighted_{FORECAST_HORIZON}"] = row[f"beat_{FORECAST_HORIZON}"] = None
                else:
                    beat, weight = float(move[0] > move[1]), 2 * forecast - 1
                    row[f"beat_{FORECAST_HORIZON}"] = beat
                    row[PRIMARY_MEASURE] = .25 - (forecast - beat) ** 2
                    row[f"weighted_{FORECAST_HORIZON}"] = weight * (move[0] - move[1]) - abs(weight) * 2 * COST
                rule = by_plan(stock, market, as_of, plan) if sign and status == "ok" else None
                row["adj_plan"] = 0.0 if record and not sign and status == "ok" else (rule or {}).get("adjusted")
                row["plan_exit"] = (rule or {}).get("reason")
                rows.append(row)
    return rows


# ---------------------------------------------------------------- statistics


def _verdict(low: float, high: float) -> str:
    return "above" if low > 0 else "below" if high < 0 else "inconclusive"


def _pool(values_by_event: dict, seed: str) -> dict:
    """Average within an event first; events are one per issuer, so resampling them is the cluster bootstrap."""
    means = [statistics.mean(values) for values in values_by_event.values() if values]
    if not means:
        return {"events": 0, "mean": float("nan"), "ci_low": float("nan"), "ci_high": float("nan"),
                "verdict": "inconclusive"}
    low, high = ev.bootstrap(means, seed)
    return {"events": len(means), "mean": statistics.mean(means), "ci_low": low, "ci_high": high,
            "verdict": _verdict(low, high)}


def _usable(row: dict, measure: str) -> bool:
    return row["status"] == "ok" and row["plan_status"] != "pending" and row[measure] is not None


def arm_table(rows, study: str, arms, backbones, measure: str) -> list[dict]:
    table = []
    for arm in arms:
        for group in list(backbones) + ["all"]:
            chosen = [r for r in rows if r["arm"] == arm and (group == "all" or r["backbone"] == group)
                      and _usable(r, measure)]
            made = [r for r in chosen if r["direction"] in SIGN]
            by_event = {}
            for r in chosen:
                by_event.setdefault(r["id"], []).append(r[measure])
            table.append({"study": study, "contaminated": CONTAMINATED[study], "arm": arm, "group": group,
                          "measure": measure, "event_backbones": len(chosen), "trades": len(made),
                          "trade_rate": len(made) / len(chosen) if chosen else float("nan"),
                          "hit_rate": sum(r[measure] > 0 for r in made) / len(made) if made else float("nan"),
                          "mean_per_trade": statistics.mean([r[measure] for r in made]) if made else float("nan"),
                          **_pool(by_event, f"{study}-{arm}-{group}-{measure}")})
    return table


def comparison_table(rows, study: str, pairs, backbones, measure: str) -> list[dict]:
    index = {(r["id"], r["backbone"], r["arm"]): r for r in rows}
    table = []
    for first, second in pairs:
        per_backbone = []
        pooled = {}
        for backbone in backbones:
            diffs = {}
            for (event, b, arm), row in index.items():
                other = index.get((event, b, second))
                if b == backbone and arm == first and other and _usable(row, measure) and _usable(other, measure):
                    diffs[event] = [row[measure] - other[measure]]
                    pooled.setdefault(event, []).append(row[measure] - other[measure])
            better, worse = sum(d[0] > 0 for d in diffs.values()), sum(d[0] < 0 for d in diffs.values())
            per_backbone.append({"study": study, "comparison": f"{first} - {second}", "group": backbone,
                                 "measure": measure, "pairs": len(diffs), "better": better, "worse": worse,
                                 **_pool(diffs, f"{study}-{first}v{second}-{backbone}-{measure}"),
                                 "p": ev.sign_test(better, worse)})
        for row, adjusted in zip(per_backbone, ev.holm([row["p"] for row in per_backbone])):
            row["holm_p"] = adjusted
        table += per_backbone
        # Pooled: the sign test counts events whose mean difference over backbones is above or below 0.
        means = [statistics.mean(values) for values in pooled.values()]
        better, worse = sum(m > 0 for m in means), sum(m < 0 for m in means)
        table.append({"study": study, "comparison": f"{first} - {second}", "group": "all", "measure": measure,
                      "pairs": sum(r["pairs"] for r in per_backbone), "better": better, "worse": worse,
                      **_pool(pooled, f"{study}-{first}v{second}-{measure}"), "p": ev.sign_test(better, worse),
                      "holm_p": None})
    return table


def references(study: str, events, prices: Path, tickers: dict) -> list[dict]:
    """Always long and always short, market-adjusted, one per event."""
    market = {bar.day: bar for bar in bars(_read(prices / f"{BENCHMARK}.json"))}
    table = []
    for horizon in HORIZONS[study]:
        moves = {}
        for event in events:
            ticker = tickers[event["id"]]["ticker"]
            if ticker:
                status, found = outcome(bars(_read(prices / f"{ticker}.json")), market,
                                        date.fromisoformat(event["date"]), (horizon,))
                if status == "ok" and horizon in found:
                    moves[event["id"]] = found[horizon][0] - found[horizon][1]
        for name, sign in (("always_long", 1), ("always_short", -1)):
            table.append({"study": study, "strategy": name, "measure": f"adj_{horizon}",
                          **_pool({k: [sign * v - 2 * COST] for k, v in moves.items()}, f"{study}-{name}-{horizon}")})
    return table


def report(study: str, events, store: ev.Store, prices: Path, tickers: dict, backbones, arms) -> dict:
    rows = trades(study, events, store, prices, tickers, backbones, arms)
    pairs = [pair for pair in COMPARISONS if set(pair) <= set(arms)]
    trade_measure = f"adj_{PRIMARY_HORIZON[study]}"
    measures = ([PRIMARY_MEASURE, f"weighted_{FORECAST_HORIZON}"] + [f"adj_{h}" for h in HORIZONS[study]]
                + [f"raw_{PRIMARY_HORIZON[study]}", "adj_plan"])
    arm_rows = [row for measure in measures for row in arm_table(rows, study, arms, backbones, measure)]
    comparison_rows = [row for measure in measures for row in comparison_table(rows, study, pairs, backbones, measure)]

    def pooled(measure, pair=PRIMARY):
        return next((row for row in comparison_rows if row["comparison"] == f"{pair[0]} - {pair[1]}"
                     and row["group"] == "all" and row["measure"] == measure), None)

    excluded = {}
    for row in rows:
        if row["status"] != "ok":
            excluded.setdefault(row["status"], set()).add(f"{row['id']} {row['ticker'] or ''}".strip())
    usable = [row for row in rows if row["status"] == "ok" and row["plan_status"] != "pending"]
    forecasts = []
    for arm in arms:
        values = [row["p_outperform"] for row in usable if row["arm"] == arm and row["p_outperform"] is not None]
        forecasts.append({"arm": arm, "forecasts": len(values),
                          "mean_p": statistics.mean(values) if values else float("nan"),
                          "sd_p": statistics.pstdev(values) if values else float("nan"),
                          "share_not_half": sum(v != NO_FORECAST for v in values) / len(values) if values else float("nan"),
                          "skill": next((r for r in arm_rows if r["arm"] == arm and r["group"] == "all"
                                         and r["measure"] == PRIMARY_MEASURE), {}).get("verdict")})
    decision = None
    primary, trade = pooled(PRIMARY_MEASURE), pooled(trade_measure)
    if not CONTAMINATED[study] and primary:
        decision = {"comparison": primary["comparison"], "measure": PRIMARY_MEASURE, "verdict": primary["verdict"],
                    "outcome": {"above": "hypothesis_improves_forecast", "below": "hypothesis_hurts_forecast"}.get(
                        primary["verdict"], "no_detectable_difference"),
                    "unrealised_event_backbones": sum(row[PRIMARY_MEASURE] is None for row in usable),
                    "forecast_information": {f["arm"]: f["skill"] for f in forecasts},
                    "secondary_trade": None if trade is None else {
                        "measure": trade_measure, "verdict": trade["verdict"],
                        "outcome": {"above": "hypothesis_improves_trade", "below": "hypothesis_hurts_trade"}.get(
                            trade["verdict"], "no_detectable_difference")}}
    summary = {"study": study, "version": VERSION, "contaminated": CONTAMINATED[study],
               "primary_measure": PRIMARY_MEASURE, "trade_measure": trade_measure, "forecasts": forecasts,
               "excluded": {k: sorted(v) for k, v in excluded.items()},
               "plans": {status: sum(r["plan_status"] == status for r in rows if r["status"] == "ok")
                         for status in ("planned", "no_card", "plan_failed", "pending")},
               "arms": [r for r in arm_rows if r["group"] == "all"],
               "comparisons": [r for r in comparison_rows if r["group"] == "all"],
               "references": references(study, events, prices, tickers), "decision": decision}
    folder = store.root / "report"
    folder.mkdir(parents=True, exist_ok=True)
    ev._write_csv(folder / "trades.csv", rows)
    ev._write_csv(folder / "arms.csv", arm_rows)
    ev._write_csv(folder / "comparisons.csv", comparison_rows)
    ev._write_csv(folder / "references.csv", summary["references"])
    (folder / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    return summary


# ---------------------------------------------------------------- command line


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("phase", choices=("tickers", "prices", "plan", "report", "spend"))
    parser.add_argument("--study", choices=STUDIES, default="dev72")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--cards", type=Path, default=ev.OUTPUT, help="the economic-generation output folder")
    parser.add_argument("--cache", type=Path, default=cohort.CACHE, help="EDGAR submissions (tickers phase)")
    parser.add_argument("--events", help="comma-separated event ids (smoke runs)")
    parser.add_argument("--backbones", help=f"comma-separated subset of {','.join(ev.MODELS)}")
    parser.add_argument("--arms", default=DEFAULT_ARMS, help=f"comma-separated subset of {','.join(ARMS)}")
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--max-calls", type=int)
    parser.add_argument("--refresh", action="store_true", help="prices: fetch again even if cached")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    root = Path.cwd()
    if args.phase == "spend":
        print(json.dumps(spent(args.output), indent=1))
        return
    all_events, event_source = ev.load_events(root, args.study)
    events = [e for e in all_events if e["id"] in ev.subset([e["id"] for e in all_events], args.events)]
    out, prices = args.output / f"{args.study}-{VERSION}", args.output / "prices"
    if args.phase == "tickers":
        path = tickers_path(root, args.study)
        if path.exists():
            raise SystemExit(f"{path} exists; tickers are fixed before any plan is bought")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(build_tickers(all_events, args.cache), ensure_ascii=False, indent=1) + "\n")
        print(path.read_text())
        return
    tickers = json.loads(tickers_path(root, args.study).read_text())
    if args.phase == "prices":
        days = [date.fromisoformat(e["date"]) for e in all_events]
        start = min(days) - timedelta(days=7)
        end = min(date.today() + timedelta(days=1), max(days) + timedelta(days=200))
        wanted = sorted({t["ticker"] for t in tickers.values() if t["ticker"]} | {BENCHMARK})
        for ticker in wanted:
            if args.refresh or not (prices / f"{ticker}.json").exists():
                fetch(ticker, start, end, prices)
                time.sleep(0.3)
            print(ticker, len(bars(_read(prices / f"{ticker}.json"))))
        return
    seal(root, out, args.cards, args.study, event_source)
    backbones, arms = ev.subset(ev.MODELS, args.backbones), [a for a in ARMS if a in ev.subset(ARMS, args.arms)]
    store = open_store(out, max_calls=args.max_calls)
    if args.phase == "plan":
        market = {bar.day: bar for bar in bars(_read(prices / f"{BENCHMARK}.json"))}
        if not market:
            raise SystemExit("Fetch prices first: the plan phase only buys plans for events with a price at entry")
        tradable = [e for e in events if tickers[e["id"]]["ticker"] and outcome(
            bars(_read(prices / f"{tickers[e['id']]['ticker']}.json")), market, date.fromisoformat(e["date"]), ())[0] == "ok"]
        unit = unit_costs(args.cards, args.output)
        for arm in arms:
            jobs = jobs_for(store, args.cards, args.study, tradable, backbones, arm)
            estimate = sum(unit[backbone] for _, backbone in jobs)
            print(json.dumps({"arm": arm, "jobs": len(jobs), "usd_estimate": round(estimate, 2),
                              "tradable_events": len(tradable), **spent(args.output)}))
            if args.dry_run:
                continue
            reason = guard(args.output, args.study, estimate)
            if reason:
                print(json.dumps({"stopped_before": arm, "reason": reason}))
                break
            # Card arms whose card job is still pending get no plan now; a later run picks them up.
            ev.dispatch(store, plan_one, [(row, b, arm, args.cards, args.study) for row in tradable for b in backbones],
                        args.workers, f"trade-plan-{args.study}-{arm}")
            if store.stop.is_set():
                print(json.dumps({"stopped": arm, "calls": store.calls}))
                break
    else:
        summary = report(args.study, events, store, prices, tickers, backbones, arms)
        shown = [{k: row[k] for k in ("arm", "measure", "events", "trades", "hit_rate", "mean", "ci_low", "ci_high")}
                 for row in summary["arms"] if row["measure"] in (summary["primary_measure"], summary["trade_measure"])]
        print(json.dumps({"contaminated": summary["contaminated"], "excluded": summary["excluded"],
                          "plans": summary["plans"], "forecasts": summary["forecasts"], "arms": shown,
                          "decision": summary["decision"]}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
