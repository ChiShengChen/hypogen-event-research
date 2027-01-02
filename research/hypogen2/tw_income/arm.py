"""One arm, run as a live event with the product's own code, a fixed clock and saved answers in place of the model.

  arm.py ROOT EVENTS.json COLLECTED.json TABLES.json ANSWERS.json OUT.json

``ROOT`` is main for one arm and this branch for the other. Both get the same first collection and look up
the same companies in TABLES, rows copied from the official files. Main asks for monthly revenue and
company profiles only, this branch for the latest report too.
"""
from pathlib import Path
import csv, importlib.util, io, json

spec = importlib.util.spec_from_file_location("tw_arm", Path(__file__).resolve().parents[1] / "tw_open_data" / "arm.py")
tw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tw)
base, official = tw.base, tw.official
# The page reader of this environment got an error page for this file, so the program gets one too.
REFUSED = {"t187ap06_O_ci": "<html>FOR SECURITY REASONS, THIS PAGE CAN NOT BE ACCESSED.</html>"}


def site(tables):
    """``get(url)`` that gives the copied rows in the form of the official files."""

    def get(url):
        name, out = url.removeprefix(official.SITE).removesuffix(".csv"), io.StringIO()
        if name in REFUSED:
            return REFUSED[name].encode()
        rows, form = list(tables.get(name, {}).values()), next(f for f in official.COLUMNS if name.startswith(f.split("_")[0]))
        writer = csv.DictWriter(out, list(rows[0]) if rows else official.COLUMNS[form], quoting=csv.QUOTE_ALL)
        writer.writeheader()
        writer.writerows(rows)
        return out.getvalue().encode("utf-8-sig")

    return get


if __name__ == "__main__":
    tw.site = site
    events, collected, tables, answers = (json.load(open(p, encoding="utf-8")) for p in base.paths[:4])
    out = {e["id"]: tw.run(e, collected[e["id"]], tables, answers) for e in events}
    json.dump(out, open(base.paths[4], "w", encoding="utf-8"), ensure_ascii=False)
