"""Optional, explicit inputs for the V24 branch only."""

from datetime import date
from typing import Annotated

from pydantic import Field, model_validator

from .schema import Amount, Nonempty, Schema
from .sec_quarters import Snapshot

Positive = Annotated[Amount, Field(gt=0)]


class Peer(Schema):
    industry: Nonempty
    snapshot: Snapshot


class PeerPool(Schema):
    industry: Nonempty
    peers: list[Peer] = Field(min_length=1, max_length=60)

    @model_validator(mode="after")
    def unique(self):
        for key in ("issuer", "cik"):
            if len({getattr(p.snapshot, key) for p in self.peers}) != len(self.peers):
                raise ValueError("相同公司不能重複計入參考樣本")
        return self


class Sensitivity(Schema):
    """Analyst assumptions, explicitly conditional on the matched quarter consensus."""

    fiscal_year_end: date
    annual_eps: Positive
    annual_shares: Positive
    multiples: list[Positive] = Field(min_length=1, max_length=9)
    assumption: Nonempty

    @model_validator(mode="after")
    def distinct(self):
        if len(set(self.multiples)) != len(self.multiples):
            raise ValueError("估值倍數須各不相同")
        return self
