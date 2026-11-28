"""Run the historical guidance arithmetic implementation on archived model outputs."""

import argparse
from contextlib import contextmanager
from decimal import Decimal
from hashlib import sha256
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
HISTORICAL = HERE / "historical"
BASE = "91ea253a190324ccf377b80205ba547b328c03d9"
YTD = ("prior_reported_in_period", "reported_in_period")
MONEY_ITEMS = ("implied_remainder_prior", "implied_remainder_new", "implied_remainder_change")
VARIANTS = {"original": (), "prior_only": YTD[:1], "latest_only": YTD[1:], "both": YTD}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


@contextmanager
def restored():
    with TemporaryDirectory(prefix="operand-historical-") as tmp:
        checkout = Path(tmp)
        archive = subprocess.check_output(["git", "archive", BASE, "benchmarks", "research_app"], cwd=ROOT)
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            tar.extractall(checkout, filter="data")
        subprocess.run(["git", "apply", "--check", str(HISTORICAL / "replay.patch")], cwd=checkout, check=True)
        subprocess.run(["git", "apply", str(HISTORICAL / "replay.patch")], cwd=checkout, check=True)
        archive = checkout / "output" / "guidance-arithmetic-v2"
        shutil.copytree(HISTORICAL, archive)
        checks = {}
        for entry in (archive / "versions.sha256").read_text().splitlines():
            expected, name = entry.split(maxsplit=1)
            if digest(checkout / name) != expected:
                raise ValueError(f"Archived version hash mismatch: {name}")
            checks[name] = expected
        yield checkout, archive, checks


def signed_error(answers, gold):
    return {name: format(Decimal(answers[name]) - Decimal(gold[name]), "f")
            if name in gold and answers.get(name) not in (None, "unknown") else None for name in MONEY_ITEMS}


def evaluate(bench, case, blocks, answer, gold_refs, expected):
    located = answer["figures"]
    metrics = {}
    for label, replacements in VARIANTS.items():
        figures = [f for f in located if f["name"] not in replacements]
        figures += [{"name": name, **ref} for name in replacements for ref in gold_refs.get(name, ())]
        extraction = bench.Extraction(figures=figures, reason=answer["reason"])
        answers, errors = bench.harness_answers(case, blocks, extraction)
        totals = {}
        for name in YTD:
            refs = [bench.FigureRef.model_validate({k: v for k, v in f.items() if k != "name"})
                    for f in figures if f["name"] == name]
            if refs and name not in errors:
                totals[name] = str(bench.figure_value(name, refs, blocks))
        signed = signed_error(answers, expected)
        previous, latest, change = (Decimal(signed[name]) if signed[name] is not None else None for name in MONEY_ITEMS)
        metrics[label] = {
            "answers": answers, "figure_errors": errors, "replaced": list(replacements),
            "ytd_totals": totals, "signed_errors_usd": signed,
            "complete_numeric": all(amount is not None for amount in (previous, latest, change)),
            "numeric_exact": (previous, latest, change) == (0, 0, 0),
            "exact_cancellation": previous is not None and previous != 0 and previous == latest and change == 0,
            "delta_self_consistent": previous is not None and latest is not None and change == latest - previous,
        }
    return metrics


def historical(archive):
    from benchmarks import guidance_arithmetic as bench

    frozen, requests = bench.read_sealed(archive)
    protocol = read(archive / "protocol.json")
    receipts = read(archive / "receipts.json")
    legacy_repairs = {(row["case"], row["repeat"]): row for row in read(archive / "ytd-diagnostic.json")}
    rows = []
    for identifier, frozen_row in frozen.items():
        case = bench.Case.model_validate(frozen_row["case"])
        blocks = bench.case_blocks(case)
        expected = bench.gold(case, blocks)
        if {name: str(value) for name, value in expected.items()} != frozen_row["gold"]:
            raise ValueError(f"Gold changed: {identifier}")
        if bench.requests_for(case, blocks) != requests[identifier]:
            raise ValueError(f"Regenerated requests differ: {identifier}")
        for repeat in range(1, protocol["repeats"] + 1):
            direct, extraction = (receipts[f"{identifier}~r{repeat}-{arm}"] for arm in bench.ARMS)
            for arm, receipt in zip(bench.ARMS, (direct, extraction)):
                if bench.equal.digest(requests[identifier][arm]) != receipt["request_sha256"]:
                    raise ValueError(f"Original request digest differs: {identifier}/{repeat}/{arm}")
            direct_run = bench.transform("astra", (case, blocks), direct["output"])["answers"]
            if direct_run != direct["answers"]:
                raise ValueError(f"Direct answers differ: {identifier}/{repeat}")
            replay = evaluate(bench, case, blocks, extraction["output"], case.model_dump()["figures"], expected)
            original = replay["original"]
            if original["answers"] != extraction["answers"] or original["figure_errors"] != extraction["figure_errors"]:
                raise ValueError(f"Restored verifier differs: {identifier}/{repeat}")
            if saved := legacy_repairs.get((identifier, repeat)):
                if replay["both"]["answers"] != saved["replay_answers"] or replay["both"]["figure_errors"] != saved["replay_errors"]:
                    raise ValueError(f"Restored intervention differs: {identifier}/{repeat}")
            rows.append({"issuer": case.issuer, "case": identifier, "repeat": repeat,
                         "answerable": not case.undetermined, "gold": frozen_row["gold"], "direct": direct_run,
                         "original_grade": bench.grade(case, expected, original["answers"]),
                         "replay": replay})
    return rows


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inside", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--out", type=Path, default=HERE / "results" / "historical.json")
    args = parser.parse_args()
    if args.inside:
        sys.path.insert(0, str(Path.cwd()))
        dump(args.out, historical(args.inside))
        return
    with restored() as (checkout, archive, checks):
        subprocess.run([sys.executable, str(Path(__file__).resolve()), "--inside", str(archive),
                        "--out", str(args.out.resolve())], cwd=checkout, check=True)
    rows = read(args.out)
    positives = [row for row in rows if row["answerable"]]
    manifest = {"base_commit": BASE, "historical_versions": checks,
                "patch_sha256": digest(HISTORICAL / "replay.patch"), "file_sha256": {
                    str(path.relative_to(HISTORICAL)): digest(path) for path in sorted(HISTORICAL.rglob("*")) if path.is_file()},
                "replayed_pairs": len(rows), "positive_replies": len(positives),
                "original_exact_cancellations": sum(r["replay"]["original"]["exact_cancellation"] for r in positives),
                "both_ytd_replacements_exact": sum(r["replay"]["both"]["numeric_exact"] for r in positives)}
    dump(args.out.with_name("historical-provenance.json"), manifest)
    print(json.dumps({key: value for key, value in manifest.items() if isinstance(value, int)}))


if __name__ == "__main__":
    main()
