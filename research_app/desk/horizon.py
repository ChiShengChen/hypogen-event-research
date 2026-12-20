"""Four-quarter hypotheses. Historical inputs only, no connection to settlement."""

from datetime import date
from math import fsum
from statistics import median

from pydantic import Field, model_validator

from .. import analyst_numbers as fin
from .. import tw_earnings as tw
from ..schema import Schema

VERSION = "9.0-research"
WEIGHTS = (0.5, 0.25, 0.125)


class Pricing(Schema):
    """Month-end information, supplied separately from operating evidence."""

    code: str = Field(pattern=r"^[0-9]{4}$")
    as_of: date
    source: tw.Url
    locator: fin.Locator
    close: fin.Positive
    history_pe: dict[fin.Month, fin.Positive] = Field(max_length=12)
    peers: dict[str, fin.Positive] = Field(default_factory=dict, max_length=2000)
    comparable: bool = Field(strict=True)

    @model_validator(mode="after")
    def check(self):
        tw.check_link(self.source)
        if self.as_of != fin.month_end(str(self.as_of)[:7]):
            raise ValueError("請以曆月月底作為估值基準日。")
        for key in self.history_pe:
            end = fin.month_end(key)
            lag = 12 * (self.as_of.year - end.year) + self.as_of.month - end.month
            if not 0 <= lag < 12:
                raise ValueError("只能使用基準月及之前十一個月的已知正本益比。")
        for code in self.peers:
            if (
                len(code) != 4
                or not code.isascii()
                or not code.isdigit()
                or code == self.code
            ):
                raise ValueError("同業須為其他公司的四碼代號。")
        return self


def project(past, first_v4, first_v6):
    """Carry last year's matching seasons. Propagation is a separate hypothesis."""
    if len(past) != 4:
        raise ValueError("four consecutive historical quarters required")
    shock = first_v6 - past[0]
    paths = {
        "trailing": list(past),
        "v4": [first_v4, *past[1:]],
        "v6": [first_v6, *past[1:]],
    }
    for arm, sign in (("persist", 1), ("reverse", -1)):
        paths[arm] = [first_v6] + [
            base + sign * w * shock for base, w in zip(past[1:], WEIGHTS, strict=True)
        ]
    totals = {k: fsum(v) for k, v in paths.items()}
    # Handle a reported -0.1 -0.2 +0.3, without letting machine error trigger a P/E.
    totals = {k: (v if abs(v) > 1e-10 else 0.0) for k, v in totals.items()}
    return {
        "paths": paths,
        "totals": totals,
        "shock": shock,
        "threshold": (paths["persist"][1] + past[1]) / 2
        if abs(shock) > 1e-10
        else None,
        "persist_if": "above" if shock > 1e-10 else "below" if shock < -1e-10 else None,
        "band": [
            min(totals[a] for a in ("v6", "persist", "reverse")),
            max(totals[a] for a in ("v6", "persist", "reverse")),
        ],
    }


def value(projection, pricing):
    """Each arm abstains separately. No outcome price is accepted by this function."""
    if pricing is None:
        return {"status": "no_market"}
    p = pricing
    counts = len({(k[:4], (int(k[-2:]) - 1) // 3) for k in p.history_pe})
    result = {
        "close": p.close,
        "month": str(p.as_of)[:7],
        "due": f"{p.as_of.year + 1}-{p.as_of.month:02d}",
        "months": len(p.history_pe),
        "quarters": counts,
        "peers": len(p.peers),
    }
    t = projection["totals"]
    if not p.comparable:
        return dict(result, status="basis")
    if t["trailing"] <= 0:
        return dict(result, status="loss")
    historic = (
        median(p.history_pe.values())
        if len(p.history_pe) >= 6 and counts >= 3
        else None
    )
    peer = median(p.peers.values()) if len(p.peers) >= 5 else None
    spot = p.close / t["trailing"]
    combined = median([spot, historic, peer]) if historic and peer else None

    def target(eps, multiple):
        return eps * multiple if eps > 0 and multiple else None

    arms = {
        "flat": p.close,
        "trailing_history": target(t["trailing"], historic),
        "v6_spot": target(t["v6"], spot),
        "v4_history": target(t["v4"], historic),
        "eps_only": target(t["v6"], historic),
        "pe_only": target(t["v4"], combined),
        "both": target(t["v6"], combined),
    }
    status = (
        "forecast_loss"
        if t["v6"] <= 0
        else "short_history"
        if not historic
        else "short_peers"
        if not peer
        else "available"
    )
    low, high = projection["band"]
    band = None
    if combined and low > 0:
        band = [low * min(spot, historic, peer), high * max(spot, historic, peer)]
    return dict(
        result,
        status=status,
        prices=arms,
        band=band,
        spot=spot,
        history=historic,
        peer=peer,
        combined=combined,
        implied_eps=p.close / combined if combined else None,
    )


def review(data, report, pricing=None):
    p = data.packet
    if pricing is not None and (p.code, p.as_of) != (pricing.code, pricing.as_of):
        raise ValueError("估值公司與基準日須和研究資料一致。")
    result = {
        "version": VERSION,
        "published": False,
        "periods": [fin.quarter(p.sales.brief.first, i) for i in range(4)],
    }
    if not report["shares_m"] or report["v6_shadow"]["eps"] is None:
        return dict(result, status="no_shares")
    projection = project(
        [s.eps for s in p.quarters[-4:]],
        report["v3"]["eps"],
        report["v6_shadow"]["eps"],
    )
    return dict(
        result, status="research", **projection, valuation=value(projection, pricing)
    )
