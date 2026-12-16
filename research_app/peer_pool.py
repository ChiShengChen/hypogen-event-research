"""Build a V24 research peer pool from local snapshots. Never fetch or refresh filings."""

import argparse
import json
from pathlib import Path

from .economic_inputs import Peer, PeerPool
from .sec_quarters import Snapshot


def build(ticker, groups, source):
    if not isinstance(groups, dict) or not all(isinstance(items, list) for items in groups.values()):
        raise ValueError("產業設定須為產業名稱對應公司代號清單")
    memberships = {}
    for industry, names in groups.items():
        for name in names:
            if name in memberships:
                raise ValueError(f"{name} 重複出現在產業設定")
            memberships[name] = industry
    if ticker not in memberships:
        raise ValueError("產業設定缺少研究標的")
    peers = []
    for path in sorted(source.glob("*.json")):
        if path.stem not in memberships or path.stem == ticker:
            continue
        book = Snapshot.model_validate_json(path.read_bytes())
        if book.issuer != path.stem:
            raise ValueError("SEC 代號與檔名不符")
        peers.append(Peer(industry=memberships[book.issuer], snapshot=book))
    if not peers:
        raise ValueError("缺少其他公司的本機季報快照")
    return PeerPool(industry=memberships[ticker], peers=peers)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ticker")
    parser.add_argument("--groups", required=True, type=Path)
    parser.add_argument("--snapshots", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if args.out.resolve().parent == args.snapshots.resolve():
        parser.error("請將參考樣本與個別公司的快照分開存放")
    group_map = json.loads(args.groups.read_text(encoding="utf-8"))
    pool = build(args.ticker.upper(), group_map, args.snapshots)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(pool.model_dump_json(exclude_none=True) + "\n", encoding="utf-8")
    print(args.ticker.upper(), pool.industry, len(pool.peers))
