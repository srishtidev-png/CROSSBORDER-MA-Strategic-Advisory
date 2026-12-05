"""Announcement-date financial model. All model amounts are USD millions."""

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESEARCH = ROOT / "data" / "synthetic"
CUTOFF = "2023-12-18"
FLOW_METRICS = ("revenue", "ebit", "da", "interest", "tax", "net_income", "cfo", "capex")


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def load_research():
    tables = {path.stem: read_csv(path) for path in sorted(RESEARCH.glob("*.csv"))}
    validate_source_vintage(tables)
    return tables


def validate_source_vintage(tables):
    sources = {row["id"]: row for row in tables["sources"]}
    for rows in tables.values():
        for row in (row for row in rows if "source" in row):
            phase = row.get("phase", "announcement")
            for key in ("source", "statement_source"):
                if key not in row:
                    continue
                source = sources[row[key]]
                if source["phase"] != phase or (source["published"] <= CUTOFF) != (phase == "announcement"):
                    raise ValueError(f"Invalid source vintage: {row}")


def historical_ltm(tables):
    flows = {row["period"]: row for row in tables["target_flows"]}
    ltm = {
        metric: float(flows["FY2022"][metric]) + float(flows["9M2023"][metric])
        - float(flows["9M2022"][metric])
        for metric in FLOW_METRICS
    }
    ltm["ebitda"] = ltm["ebit"] + ltm["da"]
    ltm["cash_flow_after_capex"] = ltm["cfo"] - ltm["capex"]
    return ltm


def forecast(revenue, assumptions):
    """Calendar 2024–28 forecast using September LTM as the opening revenue proxy."""
    rows = []
    for year in range(2024, 2029):
        sales = revenue * (1 + assumptions["growth"])
        ebitda = sales * assumptions["margin"]
        da = sales * assumptions["da"]
        ebit = ebitda - da
        nopat = ebit * (1 - assumptions["tax"])
        capex = sales * assumptions["capex"]
        change_nwc = (sales - revenue) * assumptions["nwc"]
        rows.append(dict(year=year, revenue=sales, ebitda=ebitda, da=da, ebit=ebit,
                         nopat=nopat, capex=capex, change_nwc=change_nwc,
                         ufcf=nopat + da - capex - change_nwc))
        revenue = sales
    return rows


def wacc(a):
    equity_cost = a["risk_free"] + a["beta"] * a["erp"]
    return equity_cost * (1 - a["debt_weight"]) + a["cost_debt"] * (1 - a["tax"]) * a["debt_weight"]


def dcf(rows, discount_rate, perpetual_growth):
    if discount_rate <= perpetual_growth or discount_rate <= -1:
        raise ValueError("WACC must exceed terminal growth and be greater than negative 100 percent")
    explicit = sum(row["ufcf"] / (1 + discount_rate) ** n for n, row in enumerate(rows, 1))
    terminal = rows[-1]["ufcf"] * (1 + perpetual_growth) / (discount_rate - perpetual_growth)
    terminal_pv = terminal / (1 + discount_rate) ** len(rows)
    return {"explicit_pv": explicit, "terminal_pv": terminal_pv, "enterprise_value": explicit + terminal_pv}


def run_model(mode="research"):
    if mode not in {"research", "demo"}:
        raise ValueError("Mode must be research or demo")
    tables = load_research() if mode == "research" else None
    # The demo uses the same explicitly illustrative model policy with separate underlying data.
    assumptions = {row["name"]: float(row["value"]) for row in read_csv(RESEARCH / "assumptions.csv")}
    if mode == "research":
        history = historical_ltm(tables)
        balance = max(tables["target_balance"], key=lambda row: row["end"])
        cash = float(balance["cash"])
        debt = float(balance["current_debt"]) + float(balance["long_term_debt"])
    else:
        fixture = {row["metric"]: float(row["value"]) for row in read_csv(ROOT / "data/demo/input.csv")}
        history = {"revenue": fixture["revenue"]}
        cash, debt = fixture["cash"], fixture["debt"]
    rows = forecast(history["revenue"], assumptions)
    rate = wacc(assumptions)
    growth = assumptions["terminal_growth"]
    valuation = dcf(rows, rate, growth)
    valuation.update(wacc=rate, growth=growth, cash=cash, debt=debt,
                     equity_value=valuation["enterprise_value"] + cash - debt)
    sensitivity = [
        dict(wacc=rate + shift, terminal_growth=growth + growth_shift,
             enterprise_value=dcf(rows, rate + shift, growth + growth_shift)["enterprise_value"])
        for shift in (-.02, -.01, 0, .01, .02)
        for growth_shift in (-.01, -.005, 0, .005, .01)
    ]
    result = dict(mode=mode, history=history, forecast=rows, valuation=valuation, sensitivity=sensitivity)
    if tables:
        from crossborder.audit import valuation_audit
        from crossborder.comparables import comparable_rows, precedent_rows
        from crossborder.statements import standalone_model
        from crossborder.transaction import transaction_model

        result.update(standalone_model(tables, rows, assumptions["tax"], history["interest"]))
        result.update(transaction_model(tables, result, assumptions["tax"], assumptions["cost_debt"]))
        result.update(trading_comparables=comparable_rows(tables), precedent_analysis=precedent_rows(tables))
        public_terms = {row["metric"]: float(row["value"]) for row in tables["terms"]
                        if row["phase"] == "announcement"}
        result["premium"] = [{"offer": public_terms["offer"], "close": public_terms["december_15_share_close"],
                              "premium": public_terms["offer"] / public_terms["december_15_share_close"] - 1}]
        result.update(valuation_audit(result, public_terms, assumptions))
    return result
