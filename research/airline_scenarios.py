"""Compute conditional reversal thresholds from each sealed hypothesis without outcomes."""

import argparse
from research import airline_generation as gen
from research.counterfactual_run import write_once
from research.statement_evaluation import write_csv


def thresholds(c, p):
    if "invalid" in p:
        return {}
    fixed = p["implied"]
    anchor = gen.anchor(c)
    band = c["q2_prior"]["total"] / 100

    def solve(revenue, op):
        return dict(
            yield_c_for_R=(revenue - fixed["other"]) * 100 / fixed["rpm"],
            load_pct_for_R=(revenue - fixed["other"])
            * 10000
            / (fixed["yield_c"] * fixed["asm"]),
            rpm_for_R=(revenue - fixed["other"]) * 100 / fixed["yield_c"],
            casm_c_for_O=(fixed["total"] - op) * 100 / fixed["asm"],
            yield_c_for_O=(op + fixed["cost"] - fixed["other"]) * 100 / fixed["rpm"],
            rpm_for_O=(op + fixed["cost"] - fixed["other"]) * 100 / fixed["yield_c"],
        )

    return {
        str(i): solve(anchor["total"] + band * i, anchor["op"] + band * i)
        for i in (-1, 0, 1)
    } | {
        "break_even": solve(0, 0)["casm_c_for_O"],
        "one_cent_yield_m": fixed["rpm"] / 100,
        "one_pp_load_m": fixed["asm"] * fixed["yield_c"] / 10000,
        "one_cent_casm_m": -fixed["asm"] / 100,
    }


def generate(year):
    projections = gen.run(year, limit=0)
    rows = []
    for c in gen.inputs(year):
        s = c["issuer"]
        for m in ("direct_closed", "economic"):
            for rank, p in projections[s][m].items():
                t = thresholds(c, p)
                if not t:
                    continue
                for band in ("-1", "0", "1"):
                    rows.append(
                        dict(
                            issuer=s,
                            year=year,
                            method=m,
                            rank=rank,
                            boundary_pp=int(band),
                            **t[band],
                            **{k: v for k, v in t.items() if not isinstance(v, dict)}
                        )
                    )
    folder = gen.ROOT / str(year)
    write_once(
        folder / "threshold_seal.json",
        {"predictions": gen.digest(projections), "thresholds": gen.digest(rows)},
    )
    write_csv(folder / "thresholds.csv", rows)
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("year", type=int, choices=gen.YEARS)
    generate(parser.parse_args().year)
