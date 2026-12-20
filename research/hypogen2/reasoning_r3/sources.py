"""Historical cutoffs and membership. No current outcomes in the scorer's inputs."""

import gzip

from research.hypogen2.reasoning_r2.sources import digest, extract, raw_file, read

YEARS = range(2015, 2026)
QUARTERS = (2, 3)


def cutoff(year, q):
    return f"{year}-" + {2: "05-31", 3: "08-31"}[q]


def horizon(year, q):
    return f"{year}-" + {2: "09-30", 3: "12-15"}[q]


def calendar(year, q):
    return [f"{y}Q{j}" for y in (year - 2, year - 1) for j in (1, 2, 3)] + [
        f"{year}Q{j}" for j in range(1, q)
    ]


def history(rows, year, q):
    need = calendar(year, q)
    if not all(k in rows and rows[k]["filed"] <= cutoff(year, q) for k in need):
        return None
    return {k: rows[k]["level"] for k in need}


def truth(rows, year, q):
    y = rows.get(f"{year}Q{q}")
    if not y or y["filed"] > horizon(year, q):
        return None
    if y["filed"] <= cutoff(year, q):
        raise ValueError("outcome already disclosed")
    return y["level"]


def capture(root, cik):
    path = raw_file(root / "edgar", cik).with_suffix(".json.gz")
    if path.is_symlink():
        raise ValueError("unexpected archive link")
    with gzip.open(path, "rb") as f:
        data = f.read(24_000_001)
    if len(data) > 24_000_000:
        raise ValueError("unexpected archive size")
    return data


def build_training(root):
    archive = read(root / "previous.json")
    result = {}
    for row in archive:
        cik = row["cik"]
        if cik in result:
            raise ValueError("repeat training company")
        raw = capture(root, cik)
        if digest(raw) != row["sha256"]:
            raise ValueError("different training release")
        result[cik] = extract(raw, cik, until="2025-12-15", first_year=2013)
    return result


def screen(root):
    train = {r["cik"] for r in read(root / "previous.json")}
    slate = read(root / "slate.json")
    if len({r["cik"] for r in slate}) != len(slate) or any(
        r["cik"] in train for r in slate
    ):
        raise ValueError("issuer overlap")
    inputs = {}
    audit = []
    for meta in slate:
        c = meta["cik"]
        try:
            raw = capture(root, c)
        except FileNotFoundError:
            audit.append(dict(meta, status="unavailable"))
            continue
        rows = extract(raw, c, until=cutoff(2026, 2))
        eligible = history(rows, 2026, 2) is not None
        if eligible:
            inputs[c] = rows
        audit.append(
            dict(
                meta,
                sha256=digest(raw),
                status="eligible" if eligible else "incomplete",
            )
        )
    return inputs, audit


def next_round(root, audit, quarter):
    """Called only after prior decisions have been sealed."""
    if quarter not in QUARTERS:
        raise ValueError("unknown quarter")
    end = horizon(2026, quarter)
    targets = {}
    for r in audit:
        if r["status"] != "eligible":
            continue
        raw = capture(root, r["cik"])
        if digest(raw) != r["sha256"]:
            raise ValueError("capture changed")
        views = extract(raw, r["cik"], until=end)
        targets[r["cik"]] = views.get(f"2026Q{quarter}")
    return targets


def append(previous, targets, q):
    if set(previous) != set(targets):
        raise ValueError("cohort drift")
    key = f"2026Q{q}"
    if any(key in rows for rows in previous.values()):
        raise ValueError("target already present")
    return {
        c: dict(rows, **({key: targets[c]} if targets[c] else {}))
        for c, rows in previous.items()
    }
