"""Replay the three published archives offline with Python 3.10 or later."""
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent


def check_manifest(root, manifest):
    for line in (root / manifest).read_text(encoding="utf-8").splitlines():
        expected, filename = line.split("  ", 1)
        if hashlib.sha256((root / filename).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Hash mismatch: {filename}")


def read(path):
    return json.loads(path.read_bytes())


def require_equal(left, right, description):
    if left != right:
        raise ValueError(f"Mismatch: {description}")


def run():
    check_manifest(HERE, "archives.sha256")
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        for path in sorted(HERE.glob("*.zip")):
            with ZipFile(path) as archive:
                archive.extractall(root / path.stem)
        dedup = root / "Hypogen_dedup4_results"
        pool = root / "Hypogen_pool4_unblinded_results"
        new = root / "Hypogen_economics4_results"
        subprocess.run([sys.executable, "-B", "verify_results.py"], cwd=dedup, check=True)
        previous = subprocess.check_output([sys.executable, "-B", "replay_votes.py"], cwd=pool)
        require_equal(json.loads(previous), read(pool / "results/comparison.json"), "first review")
        previous_cases = {r["case"]: r for r in json.loads(previous)["cases"]}
        for manifest in ("sealed/pre-generation.sha256", "sealed/pre-vote.sha256", "results.sha256"):
            check_manifest(new, manifest)
        # The archived scorer builds the ballot from the saved model reports and returns the paired losses.
        script = (
            'from ballot import build, evaluate, read; import json; '
            'build(); print(json.dumps(evaluate(read("sealed/votes-locked.json"))))'
        )
        scores = json.loads(subprocess.check_output([sys.executable, "-B", "-c", script], cwd=new))
        require_equal(scores, read(new / "results/comparison.json"), "archived V13 scores")
        require_equal(scores, read(HERE / "scores.json"), "published V13 scores")
        votes = read(new / "sealed/votes-locked.json")
        require_equal(votes, read(HERE / "votes-locked.json"), "published votes")
        for public, archived in (("unblinded.csv", "results/unblinded.csv"),
                                 ("presented-cards.md", "review/presented-cards.md"),
                                 ("events.json", "inputs/events.json")):
            require_equal((HERE / public).read_bytes(), (new / archived).read_bytes(), public)
        old_keys = read(pool / "sealed/duel-key.json")
        keys = read(new / "sealed/key.json")
        stability = {}
        with (HERE / "unblinded.csv").open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        require_equal(sorted(row["case"] for row in rows), sorted(votes), "CSV case IDs")
        for row in rows:
            case = row["case"]
            vote = read(new / f"sealed/vote-{case}.json")
            require_equal(vote["raw"], votes[case], f"{case} original vote")
            require_equal(vote["raw"], row["raw_vote"], f"{case} CSV vote")
            for column, role in (("V12", "old"), ("V13", "new"), ("Astra", "ref")):
                label = keys[case]["labels"][role]
                require_equal(row[column + "_label"], label, f"{case} {role} label")
                require_equal(int(row[column + "_rank"]), vote["ranking"][label] + 1, f"{case} rank")
            for old_role, role in (("system", "old"), ("ref", "ref")):
                before = old_keys[case]
                after = keys[case]
                require_equal(before["verbatim"][before["role_labels"][old_role]],
                              after["verbatim"][after["labels"][role]], f"{case} control text")
            before_loss = previous_cases[case]["system_loss"]
            after_loss = scores["rows"][case]["old_vs_ref"]
            stability[case] = {"previous_old_loss": before_loss, "current_old_loss": after_loss,
                               "changed": before_loss != after_loss}
        require_equal(stability, read(HERE / "control-stability.json"), "control ratings across rounds")
        print("V12 and V13 mean loss against Astra:", scores["mean_loss"]["old_vs_ref"],
              scores["mean_loss"]["new_vs_ref"])
        print("V13 vs V12:", scores["direct_record"], "Advance:", scores["advance_to_fresh_cases"])
        print("Control preference reversals:", sum(r["changed"] for r in stability.values()), "/", len(rows))


if __name__ == "__main__":
    run()
