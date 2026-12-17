"""Forecast all registered controls through the product. This module never opens an outcome file."""

from ..lock import active, digest


def forecast(req, cutoff):
    def run(**options):
        return active.predict(req.model_copy(update=options), cutoff)

    full = run()
    half = run(adoption="half")
    adaptive = run(adoption="adaptive")
    v24 = run(strategy="v24")
    stable = run(followup="stable")
    methods = {"v27": full, "half": half, "adaptive": adaptive, "v24": v24, "stable": stable}
    if not all(
        r["steps"] and r["steps"][0]["driver"] == "revenue" and r["queries"] <= 2 for r in methods.values()
    ):
        raise ValueError("Unexpected policy or budget")
    for other in (half, adaptive):
        if any(
            other[k] != full[k] for k in ("observed", "applied", "total_cost_eps", "queries", "stop_code")
        ):
            raise ValueError("Different acquisition")
        for s, t in zip(full["steps"], other["steps"], strict=True):
            if (s["driver"], s["after"], s["ranking"]) != (
                t["driver"],
                t["update"]["full_eps"],
                t["ranking"],
            ):
                raise ValueError("Different proposal")
        if full["steps"][0]["after"] != other["steps"][0]["after"]:
            raise ValueError("Changed anchor")
    eps = {k: r["rows"]["eps"]["revised"] for k, r in methods.items()}
    orders = {k: list(r["observed"]) for k, r in methods.items()}
    for name in ("v24", "v27"):
        eps[name + "_one"] = methods[name]["steps"][0]["after"]
        orders[name + "_one"] = ["revenue"]
    eps["ignore"] = eps["v27_one"]
    orders["ignore"] = orders["v27"]
    nodes = (adaptive["routing"] or {}).get("nodes", {})
    return {
        "cik": req.snapshot.cik,
        "as_of": cutoff.isoformat(),
        "input": digest(req.snapshot.model_dump(mode="json", exclude_none=True)),
        "trace": {k: digest(r) for k, r in methods.items()},
        "eps": eps,
        "order": orders,
        "verdict": {k: r["verdict"] for k, r in methods.items()},
        "target": full["target_eps"],
        "steps": [{"driver": s["driver"], "after": s["after"], **s["update"]} for s in adaptive["steps"]],
        "nodes": {
            k: {field: n.get(field) for field in ("direction", "static_probability", "probability")}
            for k, n in nodes.items()
        },
    }
