"""Build and seal the issuer cohort for the economic-generation study.

PROTOCOL.md steps 1-2: before any arm runs, pick 12 development events and a
48-event holdout of fresh 8-K filings, one event per issuer, excluding every
issuer an earlier study in this repository already used. The excerpt rule is
#72's (cohort.py in docs/experiments/top-one-four-backbones/audit.zip), so A0
receives the same kind of input as the earlier evaluation of #61.

    SEC_USER_AGENT="Name contact@example.com" python -m research.economic_eval_cohort build
    python -m research.economic_eval_cohort verify
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import re
import subprocess
import threading
import time
import zipfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

import httpx

OUT = Path("docs/experiments/economic-mechanism-generation/cohort")
CACHE = Path("output/economic-generation-eval/edgar")
# SEC rejects automated requests without a contact email ("Undeclared Automated Tool"), so the declared
# User-Agent comes from --user-agent or SEC_USER_AGENT and is recorded in seal.json.
USER_AGENT_ENV = "SEC_USER_AGENT"
ARCHIVES = "https://www.sec.gov/Archives/"
SALT = "econgen-2026q4"
QUARTER = (2026, 4)
WINDOW = ("2026-10-01", "2026-12-04")
SIZES = {"dev": 12, "holdout": 48}
CAPS = {"dev": 3, "holdout": 12}
PREFIX = {"dev": "DEV", "holdout": "HO"}
BATCH = 12
# 8-K item -> disclosure group, exactly as #72.
GROUPS = {"1.01": "agreements", "2.01": "transactions", "2.05": "transactions", "2.06": "transactions",
          "2.03": "financing", "3.02": "financing", "5.02": "leadership",
          "7.01": "other disclosures", "8.01": "other disclosures"}
MIN_SECTION, MAX_EXCERPT, MAX_BYTES = 620, 2100, 1_200_000
# Added before sealing: securitisation and fund filers are not operating companies.
NON_OPERATING = re.compile(r"\b(?:20\d\d-[A-Z0-9]{1,4}|RECEIVABLES|AUTO (?:LOAN|LEASE)|MASTER TRUST|"
                           r"ISSUING ENTITY|DEPOSITOR|ETF|FUND)\b")
CIK_PATTERNS = (re.compile(rb"edgar/data/0*(\d{1,10})/"), re.compile(rb'"cik"\s*:\s*"?0*(\d{1,10})'),
                re.compile(rb"[?&]CIK=0*(\d{1,10})", re.IGNORECASE))
LIST_FILE = re.compile(r"exclu|freshness", re.IGNORECASE)
SEALED_FILES = ("dev.json", "holdout.json", "exclusions.json", "cohort-log.csv")
LOG_FIELDS = ("rank", "cik", "company", "date", "filename", "outcome", "group", "item", "id")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _digits(value) -> set[str]:
    if isinstance(value, int):
        return {str(value)}
    if isinstance(value, str) and value.strip().isdigit():
        return {value.strip().lstrip("0") or "0"}
    return set()


def _exclusion_lists(data, ciks: set, names: set) -> None:
    """Prior cohorts store {"ciks": [...], "names": [...]} or a bare list of CIKs."""
    values = data if isinstance(data, list) else [v for k, v in data.items() if "cik" in k.lower()] \
        if isinstance(data, dict) else []
    for value in values:
        for item in value if isinstance(value, list) else [value]:
            ciks |= _digits(item)
    if isinstance(data, dict):
        names |= {n.strip().upper() for n in data.get("names", []) if isinstance(n, str) and len(n.strip()) > 2}


def _scan(name: str, data: bytes, ciks: set, names: set) -> int:
    before = len(ciks)
    for pattern in CIK_PATTERNS:
        ciks |= {m.decode().lstrip("0") or "0" for m in pattern.findall(data)}
    if LIST_FILE.search(name) and name.endswith(".json"):
        try:
            _exclusion_lists(json.loads(data), ciks, names)
        except (ValueError, UnicodeDecodeError):
            pass
    return len(ciks) - before


def harvest(root: Path, skip: Path) -> dict:
    """Every issuer CIK or excluded name that any committed file or archive mentions."""
    listed = subprocess.run(["git", "ls-files", "-z"], cwd=root, check=True, capture_output=True).stdout
    ciks, names, sources = set(), set(), Counter()
    for raw in filter(None, listed.split(b"\0")):
        path = raw.decode()
        if (root / path).is_relative_to(root / skip) or not (root / path).is_file():
            continue
        data = (root / path).read_bytes()
        if path.endswith(".zip"):
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                for member in archive.namelist():
                    sources[path] += _scan(member, archive.read(member), ciks, names)
        else:
            sources[path] += _scan(path, data, ciks, names)
    return {"ciks": sorted(ciks, key=int), "names": sorted(names),
            "sources": {k: v for k, v in sorted(sources.items()) if v}}


class _Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def text_of(markup: bytes) -> str:
    try:
        decoded = markup.decode("utf-8")
    except UnicodeDecodeError:
        decoded = markup.decode("cp1252", "replace")
    parser = _Text()
    parser.feed(decoded)
    parser.close()
    return " ".join("".join(parser.parts).split())


def excerpt(document: bytes) -> dict | None:
    """First 8-K item in a mapped group with a substantive section, as #72."""
    doc = document.partition(b"<DOCUMENT>")[2].partition(b"</DOCUMENT>")[0]
    name = re.search(rb"<FILENAME>([^\r\n]+)", doc)
    if not name:
        return None
    text = text_of(doc.partition(b"<TEXT>")[2].partition(b"</TEXT>")[0])
    parts = list(re.finditer(r"\bItem\s+(\d\.\d\d)\b", text, re.IGNORECASE))
    for j, match in enumerate(parts):
        group = GROUPS.get(match[1])
        if not group:
            continue
        end = parts[j + 1].start() if j + 1 < len(parts) else len(text)
        section = re.split(r"\bSIGNATURES?\b", text[match.start():end], flags=re.IGNORECASE)[0]
        if len(section) < MIN_SECTION:
            continue
        evidence = section[:MAX_EXCERPT]
        if len(section) > MAX_EXCERPT:
            evidence = evidence[:evidence.rfind(" ")]
        return {"group": group, "item": match[1], "filename": name[1].decode().strip(), "evidence": evidence}
    return None


class Sec:
    """EDGAR client: declared User-Agent, at most one request start per interval, backoff on 429/5xx."""

    def __init__(self, user_agent: str, interval: float = 0.15):
        if "@" not in user_agent:
            raise ValueError("SEC requires a User-Agent with a contact email")
        self.client = httpx.Client(headers={"User-Agent": user_agent}, timeout=30, follow_redirects=True)
        self.interval, self.lock, self.next = interval, threading.Lock(), 0.0

    def get(self, url: str, document_only: bool = False) -> bytes:
        for attempt in range(4):
            with self.lock:
                time.sleep(max(0.0, self.next - time.monotonic()))
                self.next = time.monotonic() + self.interval
            try:
                with self.client.stream("GET", url) as res:
                    res.raise_for_status()
                    buf = bytearray()
                    for block in res.iter_bytes(65536):
                        buf += block
                        if document_only and (b"</DOCUMENT>" in buf or len(buf) > MAX_BYTES):
                            break
                    return bytes(buf)
            except httpx.HTTPStatusError as exc:
                if attempt == 3 or exc.response.status_code not in (429, 500, 502, 503, 504):
                    raise
            except httpx.TransportError:
                if attempt == 3:
                    raise
            time.sleep(2 ** (attempt + 1))
        raise AssertionError("unreachable")


def master_index(cache: Path, sec: Sec) -> tuple[list[list[str]], str]:
    year, quarter = QUARTER
    path = cache / f"master-{year}Q{quarter}.idx"
    if not path.exists():
        path.write_bytes(sec.get(f"{ARCHIVES}edgar/full-index/{year}/QTR{quarter}/master.idx"))
    raw = path.read_bytes()
    rows = [line.split("|") for line in raw.decode("latin1").splitlines()]
    return [r for r in rows if len(r) == 5 and r[2] == "8-K" and WINDOW[0] <= r[3] <= WINDOW[1]], sha256(raw)


def screen(row: list[str], exclusions: dict) -> str | None:
    cik, company = row[0], row[1].upper()
    if cik.lstrip("0") in exclusions["cik_set"]:
        return "excluded_cik"
    if any(name in company for name in exclusions["names"]):
        return "excluded_name"
    if NON_OPERATING.search(company):
        return "non_operating"
    return None


def inspect(row: list[str], cache: Path, sec: Sec, exclusions: dict) -> tuple[str, dict | None, str | None]:
    reason = screen(row, exclusions)
    if reason:
        return reason, None, None
    filename = row[4]
    path = cache / filename.split("/")[-1]
    try:
        if not path.exists():
            path.write_bytes(sec.get(ARCHIVES + filename, document_only=True))
        document = path.read_bytes()
    except httpx.HTTPError:
        return "fetch_error", None, None
    found = excerpt(document)
    return ("eligible" if found else "no_eligible_item"), found, sha256(document)


def event(row: list[str], found: dict, digest: str, split: str, number: int) -> dict:
    cik, company, _, date, filename = row
    accession = filename.split("/")[-1][:-4]
    folder = filename.rsplit("/", 1)[0]
    return {"id": f"{PREFIX[split]}{number:02}", "split": split, "cik": cik, "target": company, "date": date,
            "group": found["group"], "item": found["item"],
            "url": f"{ARCHIVES}{folder}/{accession.replace('-', '')}/{found['filename']}",
            "evidence": found["evidence"], "source_submission": ARCHIVES + filename,
            "submission_sha256": digest}


def select(rows: list[list[str]], probe, workers: int = 4):
    """Walk filings in salted hash order; fill dev (cap 3/group), then holdout (cap 12/group)."""
    rows = sorted(rows, key=lambda r: sha256((SALT + r[4]).encode()))
    chosen = {split: [] for split in SIZES}
    per_group = {split: Counter() for split in SIZES}
    seen, log = set(), []
    with ThreadPoolExecutor(workers) as pool:
        for start in range(0, len(rows), BATCH):
            batch = rows[start:start + BATCH]
            for rank, (row, (outcome, found, digest)) in enumerate(zip(batch, pool.map(probe, batch)), start + 1):
                entry = {"rank": rank, "cik": row[0], "company": row[1], "date": row[3], "filename": row[4],
                         "outcome": outcome, "group": "", "item": "", "id": ""}
                if found:
                    entry.update(group=found["group"], item=found["item"])
                if outcome == "eligible":
                    split = next((s for s in SIZES if len(chosen[s]) < SIZES[s]
                                  and per_group[s][found["group"]] < CAPS[s]), None)
                    if row[0] in seen:
                        entry["outcome"] = "repeat_issuer"
                    elif split is None:
                        entry["outcome"] = "group_cap" if any(len(chosen[s]) < SIZES[s] for s in SIZES) else "full"
                    else:
                        seen.add(row[0])
                        per_group[split][found["group"]] += 1
                        chosen[split].append(event(row, found, digest, split, len(chosen[split]) + 1))
                        entry.update(outcome=split, id=chosen[split][-1]["id"])
                log.append(entry)
            if all(len(chosen[s]) == SIZES[s] for s in SIZES):
                return chosen, log, len(rows)
    raise RuntimeError(f"Window exhausted: {({s: len(v) for s, v in chosen.items()})}")


def _write_json(path: Path, value) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=1) + "\n")


def build(root: Path, out: Path, cache: Path, user_agent: str, workers: int = 4) -> dict:
    if (root / out / "seal.json").exists():
        raise FileExistsError(f"{out}/seal.json exists; a sealed cohort is never rebuilt in place")
    sec = Sec(user_agent)
    (root / out).mkdir(parents=True, exist_ok=True)
    cache.mkdir(parents=True, exist_ok=True)
    exclusions = harvest(root, out)
    exclusions["cik_set"] = set(exclusions["ciks"])
    rows, index_sha = master_index(cache, sec)
    chosen, log, total = select(rows, lambda row: inspect(row, cache, sec, exclusions), workers)
    del exclusions["cik_set"]
    for split, events in chosen.items():
        _write_json(root / out / f"{split}.json", events)
    _write_json(root / out / "exclusions.json", exclusions)
    with (root / out / "cohort-log.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, LOG_FIELDS)
        writer.writeheader()
        writer.writerows(log)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, check=True,
                            capture_output=True, text=True).stdout.strip()
    seal = {
        "sealed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "base_commit": commit, "user_agent": user_agent, "salt": SALT, "window": list(WINDOW),
        "master_index": {"url": f"{ARCHIVES}edgar/full-index/{QUARTER[0]}/QTR{QUARTER[1]}/master.idx",
                         "sha256": index_sha, "filings_in_window": total, "examined": len(log)},
        "rules": {"sizes": SIZES, "group_caps": CAPS, "groups": GROUPS, "min_section_chars": MIN_SECTION,
                  "max_excerpt_chars": MAX_EXCERPT, "non_operating": NON_OPERATING.pattern},
        "outcomes": dict(Counter(row["outcome"] for row in log)),
        "groups": {split: dict(Counter(e["group"] for e in events)) for split, events in chosen.items()},
        "excluded_issuers": {"ciks": len(exclusions["ciks"]), "names": len(exclusions["names"])},
        "files": {name: sha256((root / out / name).read_bytes()) for name in SEALED_FILES},
        "code": {path: sha256((root / path).read_bytes())
                 for path in ("research/economic_eval_cohort.py", "research/economic_generation.py")},
    }
    _write_json(root / out / "seal.json", seal)
    return seal


def load(root: Path, split: str, out: Path = OUT) -> list[dict]:
    """Sealed events for one split; refuses if any sealed file changed."""
    verify(root, out)
    return json.loads((root / out / f"{split}.json").read_text())


def verify(root: Path, out: Path = OUT) -> dict:
    seal = json.loads((root / out / "seal.json").read_text())
    changed = [name for name, digest in seal["files"].items() if sha256((root / out / name).read_bytes()) != digest]
    if changed:
        raise ValueError(f"Sealed cohort files changed: {changed}")
    events = {split: json.loads((root / out / f"{split}.json").read_text()) for split in SIZES}
    excluded = set(json.loads((root / out / "exclusions.json").read_text())["ciks"])
    ciks = [e["cik"].lstrip("0") for split in SIZES for e in events[split]]
    if len(ciks) != len(set(ciks)) or set(ciks) & excluded:
        raise ValueError("Cohort issuers overlap each other or an excluded issuer")
    if {split: len(v) for split, v in events.items()} != SIZES:
        raise ValueError("Cohort sizes differ from the protocol")
    return seal


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("phase", choices=("build", "verify"))
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--cache", type=Path, default=CACHE)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--user-agent", default=os.getenv(USER_AGENT_ENV, ""),
                        help=f"declared EDGAR User-Agent with a contact email (or set {USER_AGENT_ENV})")
    args = parser.parse_args()
    root = Path.cwd()
    result = (build(root, args.out, args.cache, args.user_agent, args.workers) if args.phase == "build"
              else verify(root, args.out))
    print(json.dumps({k: result[k] for k in ("outcomes", "groups", "excluded_issuers") if k in result}
                     | {"files": result["files"]}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
