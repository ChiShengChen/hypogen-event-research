"""Choose a fixed issuer slate using only metadata and the R1 Git snapshot."""

import json
import re
import subprocess
from hashlib import sha256

R1 = "33c13e2105883e8f7481afbc97a620e43e441276"
UNIVERSE_SHA256 = "541024468ffba36ba761963920bcebbd477bc06e059ccec093d8c15358b9f440"


def exclude(directory):
    # Scan tracked blobs (including output tables and source code), not filenames alone.
    out = subprocess.check_output(
        ["git", "ls-tree", "-r", "--name-only", R1], cwd=directory
    )
    proc = subprocess.Popen(
        ["git", "archive", "--format=tar", R1], cwd=directory, stdout=subprocess.PIPE
    )
    import tarfile

    screened = set()
    selected = set()
    old_symbols = set()
    old_numbers = set()
    with tarfile.open(fileobj=proc.stdout, mode="r|") as tree:
        for entry in tree:
            if not entry.isfile():
                continue
            raw = tree.extractfile(entry).read()
            if b"\x00" in raw[:1024]:
                continue
            if entry.name.split("/")[-1] in {"screen.json", "slate.json"}:
                screened.update(
                    re.findall(rb"(?<![a-zA-Z0-9])[A-Z]{2,5}(?![a-zA-Z0-9])", raw)
                )
                screened.update(re.findall(rb"(?<![0-9])[0-9]{10}(?![0-9])", raw))
                doc = json.loads(raw)
                if isinstance(doc, dict) and isinstance(doc.get("cases"), dict):
                    for cik, row in doc["cases"].items():
                        if isinstance(row, dict) and row.get("status") == "selected":
                            selected.add(cik)
                continue
            old_symbols.update(
                re.findall(rb"(?<![a-zA-Z0-9])[A-Z]{2,5}(?![a-zA-Z0-9])", raw)
            )
            old_numbers.update(
                int(k)
                for k in re.findall(
                    rb"(?:edgar/data/|CIK|cik[^0-9]{1,8}|[\x22\x27]0{2,})([0-9]{4,10})(?![0-9])",
                    raw,
                )
            )
    if proc.wait() != 0 or not out:
        raise ValueError("missing baseline tree")
    return old_symbols, old_numbers, screened, selected


def candidates(directory, registry, universe):
    if sha256(universe).hexdigest() != UNIVERSE_SHA256:
        raise ValueError("universe mismatch")
    old_symbols, old_numbers, screened, used = exclude(directory)
    catalog = {
        row["ticker"]: str(row["cik_str"]).zfill(10)
        for row in json.loads(registry).values()
    }
    selected = {}
    for ticker in universe.decode("ascii").split():
        cik = catalog.get(ticker)
        if (
            cik
            and cik not in used
            and ticker.encode() not in old_symbols
            and int(cik) not in old_numbers
            and int(cik) != 32604  # Connectivity probe
        ):
            selected.setdefault(cik, ticker)
    return sorted(
        selected.items(),
        key=lambda pair: sha256(("hypogen-ai-r2/" + pair[0]).encode()).hexdigest(),
    ), screened
