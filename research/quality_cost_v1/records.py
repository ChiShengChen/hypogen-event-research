"""Read sealed JSON from the checked-in bundle or the local collection directory."""
from functools import lru_cache
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import json

BASE = Path(__file__).resolve().parent
ARCHIVE = BASE / "study.zip"


@lru_cache(maxsize=1)
def bundled():
    if not ARCHIVE.exists():
        return {}
    with ZipFile(ARCHIVE) as z:
        return {k: z.read(k) for k in z.namelist()}


def exists(path):
    return path.is_file() or path.relative_to(BASE).as_posix() in bundled()


def read(path):
    key = path.relative_to(BASE).as_posix()
    if key in bundled():
        raw = bundled()[key]
        if path.exists() and path.read_bytes() != raw:
            raise ValueError(f"local record differs from bundle {key}")
        return json.loads(raw)
    return json.loads(path.read_bytes())


if __name__ == "__main__":
    rows = sorted((BASE / "outputs").glob("*.json"))
    votes = sorted((BASE / "ratings").glob("*.json"))
    extra = sorted((BASE / "independent").glob("*.json"))
    assert (len(rows), len(votes), len(extra)) == (84, 24, 12)
    keys = {k for p in rows for k in read(p)["trace"]}
    with ZipFile(ARCHIVE, "x") as z:
        for p in sorted(rows + votes + extra + [BASE / "calls" / f"{k}.json" for k in keys]):
            z.writestr(ZipInfo(p.relative_to(BASE).as_posix()), p.read_bytes(), compress_type=ZIP_DEFLATED)
