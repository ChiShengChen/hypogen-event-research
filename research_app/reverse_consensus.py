"""Conditional one-driver EPS tests. Independent ranges rank checks, never probabilities."""

from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal as D, localcontext
from itertools import product

from .earnings_baseline import fmt

CHECKS = {
    "revenue": ("營收", "損益表營收與收入認列附註"),
    "gross_margin": ("毛利率", "同口徑毛利除以營收"),
    "opex": ("營業費用", "損益表營業費用及一次性費用"),
    "recognized": ("認列量", "當期驗收並認列的數量，區分在手訂單與出貨"),
    "net_price": ("淨售價", "同品項扣除折讓後的營收除以認列量"),
    "unit_cogs": ("單位銷貨成本", "同品項銷貨成本除以認列量，核對良率與固定成本分攤"),
}
REASONS = {
    "outside": "單獨調整此項，即使取最有利端點也未達標。",
    "crosses": "區間兩端會改變是否達標的判斷。",
    "covered": "區間兩端均達標。",
    "unrated": "缺少同口徑的外部範圍，暫不排序。",
}
NOTICE = "每次只改一項，其餘固定。先查全區間未達標者，再查跨越門檻者。同級並列，優先順序不代表出錯機率。"


def solve(key, ref, *, fixed, values, ranges=None, other_gp=None, name=None, unit=None):
    """For each x solve a*x+b >= target operating income, including negative and zero slopes."""
    with localcontext() as ctx:
        ctx.prec = 80
        target = D(ref["mid"])
        tax_factor = 1 - fixed["tax_rate"]
        shares = fixed["diluted_shares"]
        other = fixed["other_after_tax"]
        expense = fixed["opex"]
        if not tax_factor or shares <= 0:
            return None
        operating = (target * shares - other) / tax_factor
        dims = tuple(values)
        if other_gp is not None:
            q, p, c = (values[k] for k in ("recognized", "net_price", "unit_cogs"))
            slopes = {"recognized": p - c, "net_price": q, "unit_cogs": -q}

            def op(recognized, net_price, unit_cogs):
                return other_gp + recognized * (net_price - unit_cogs) - expense

        else:
            slopes = {"revenue": values["gross_margin"], "gross_margin": values["revenue"], "opex": D(-1)}

            def op(revenue, gross_margin, opex):
                return revenue * gross_margin - opex

        current = op(**values)

        def eps(profit):
            return (profit * tax_factor + other) / shares

        def display(driver, value):
            if driver == "gross_margin":
                return f"{D(fmt(value*100)):,f}%"
            suffix = unit if driver == "recognized" else key["currency"]
            if driver in ("net_price", "unit_cogs"):
                suffix += "/" + unit
            return f"{D(fmt(value)):,f} {suffix}"

        checks = []
        for driver, slope in slopes.items():
            x = values[driver]
            label, source = CHECKS[driver]
            line = dict(driver=driver, label=label, anchor=fmt(x), public_check=source, priority=False)
            checks.append(line)
            if slope == 0:
                line.update(status="flat", reason=f"按目前條件，改變{label}不會影響 EPS。")
                continue
            # Solve from unrounded after-tax amounts, including equality at a range endpoint.
            required = (target * shares - other - (current - x * slope) * tax_factor) / (slope * tax_factor)
            direction = "at_least" if slope > 0 else "at_most"
            # Preserve the inequality at the model's 8-place input precision.
            quantum = D("0.00000001")
            boundary = required.quantize(quantum, rounding=ROUND_CEILING if slope > 0 else ROUND_FLOOR)
            line.update(threshold=fmt(boundary), direction=direction)
            # Gross margin is bounded above, all other drivers are nonnegative.
            if (driver == "gross_margin" and required > 1) or (
                driver != "gross_margin" and (required < 0 or (driver == "revenue" and required == 0))
            ):
                line.update(
                    status="infeasible" if current < operating else "nonbinding",
                    reason=f"{label}的等式解超出可用範圍，"
                    + ("單靠此項無法達標。" if current < operating else "在允許範圍內皆達標。"),
                )
                continue
            amount = display(driver, boundary)
            held = "、".join(CHECKS[k][0] + " " + display(k, v) for k, v in values.items() if k != driver)
            verb, fail = ("達到", "低於") if slope > 0 else ("不超過", "高於")
            subject = f"{name}的" if name else ""
            line.update(
                question=f"若{held}，其餘假設固定，{subject}{label}能否{verb} {amount}，使稀釋 EPS 達到 {ref['mid']} {key['currency']}？",
                falsifier=f"同口徑{label}{fail} {amount}，此單項路徑未達標。",
            )
            bounds = (ranges or {}).get(driver)
            status = "unrated"
            if bounds:
                low, high = (D(bounds[k]) for k in ("low", "high"))
                profits = sorted(op(**(values | {driver: v})) for v in (low, high))
                status = (
                    "outside"
                    if profits[1] < operating
                    else "crosses" if profits[0] < operating else "covered"
                )
                line.update(bounds=bounds, eps_min=fmt(eps(profits[0])), eps_max=fmt(eps(profits[1])))
            line.update(status=status, reason=REASONS[status])
        for tier in ("outside", "crosses"):
            first = [item for item in checks if item["status"] == tier]
            if first:
                for item in first:
                    item["priority"] = True
                break
        result = dict(
            issuer=key["issuer"],
            period_end=key["period_end"],
            currency=key["currency"],
            target_eps=ref["mid"],
            provider=ref["provider"],
            source=ref["source"],
            notice=NOTICE,
            anchor_eps=fmt(eps(current)),
            required_operating_income=fmt(operating),
            fixed={k: fmt(v) for k, v in fixed.items() if k not in values},
            checks=checks,
        )
        if other_gp is not None:
            result.update(product=name, unit=unit, other_gross_profit=fmt(other_gp))
            if ranges:
                profits = [
                    op(**dict(zip(dims, vs)))
                    for vs in product(*[(D(ranges[d]["low"]), D(ranges[d]["high"])) for d in dims])
                ]
                result["joint"] = dict(
                    eps_min=fmt(eps(min(profits))),
                    eps_max=fmt(eps(max(profits))),
                    can_reach=max(profits) >= operating,
                    note="量價成本上下緣交叉試算，未假定各組合都能實現。",
                )
        return result


def automatic(row):
    selected = row.get("event_update", row)
    if not selected.get("eps_gap"):
        return []
    ref = selected["eps_gap"]["consensus"]
    fixed = {k: D(row["inputs"][k]) for k in ("tax_rate", "diluted_shares", "other_after_tax", "opex")}
    values = {k: D(selected["values"][k]) for k in ("revenue", "gross_margin", "opex")}
    # Never use consensus itself, or an unverified excerpt, as corroborating evidence.
    guidance = row["references"].get("event_guidance") or row["references"].get("issuer_guidance")
    excerpt = selected.get("source", {}).get("unverified_excerpt")
    group = solve(row["key"], ref, fixed=fixed, values=values, ranges=None if excerpt else guidance)
    if not group:
        return []
    groups = [group]
    if source := row.get("product_source"):
        detail = source["product"]
        bounds = {k: detail[k] for k in ("recognized", "net_price", "unit_cogs")}
        centers = {k: (D(b["low"]) + D(b["high"])) / 2 for k, b in bounds.items()}
        units = solve(
            row["key"],
            ref,
            fixed=fixed,
            values=centers,
            ranges=bounds,
            other_gp=D(detail["other_gross_profit"]),
            name=detail["name"],
            unit=detail["unit"],
        )
        units["input_source"] = source["source"]
        groups.append(units)
    return groups


def manual(key, model, ref):
    """Use the same product replacement and full tax shield as the forward translation."""
    with localcontext() as ctx:
        ctx.prec = 80
        fixed = dict(
            opex=model.opex + model.opex_delta,
            tax_rate=model.tax_rate,
            diluted_shares=model.diluted_shares,
            other_after_tax=model.other_after_tax,
        )
        if model.before:
            old = model.before
            rest = model.revenue * model.gross_margin - old.recognized * (old.net_price - old.unit_cogs)
            inputs = dict(values=model.after.model_dump(), other_gp=rest, name="受影響產品", unit="單位")
        else:
            inputs = dict(
                values=dict(
                    revenue=model.revenue + model.revenue_delta,
                    gross_margin=model.gross_margin + model.margin_delta,
                    opex=fixed["opex"],
                )
            )
        result = solve(key, ref, fixed=fixed, **inputs)
        return [result] if result else []
