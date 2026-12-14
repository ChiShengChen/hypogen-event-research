"""Post hoc diagnostic for which incorrect drafts each pair recovers."""

import numpy as np
from lm_score import collect, encode
from metrics import common, save, rss


def main():
    ids, z, truth, props, _ = collect()
    t = {k: (h == truth).all(-1).astype(int) for k, h in props.items()}
    r = common(z, props, truth)
    g, two = t["G1"] + t["G2"], t["T1"] + t["T2"]
    wrong = t["D"] == 0
    coverage = 1 - (1 - g / 2) * (1 - two / 2)
    assert np.allclose(r["GT"]["oracle"], np.where(wrong, coverage, 1))
    rows = []
    for a in range(3):
        for b in range(3):
            mask = wrong & (g == a) & (two == b)
            rows.append(
                dict(
                    g_hits=a,
                    t_hits=b,
                    n=int(mask.sum()),
                    mixed_oracle=float(coverage[mask].sum()),
                    mixed_selected=float(r["GT"]["selected"][mask].sum()),
                    tt_selected=float(r["TT"]["selected"][mask].sum()),
                    gg_selected=float(r["GG"]["selected"][mask].sum()),
                )
            )
    save("overlap", rows)
    rows = []
    for i in np.flatnonzero(wrong):
        rows.append(
            dict(
                **ids[i],
                truth=encode(truth[i]),
                g_hits=g[i],
                t_hits=two[i],
                mixed_oracle=coverage[i],
                mixed_selected=r["GT"]["selected"][i],
                tt_selected=r["TT"]["selected"][i],
                gg_selected=r["GG"]["selected"][i]
            )
        )
    save("initial_misses", rows)


if __name__ == "__main__":
    main()
