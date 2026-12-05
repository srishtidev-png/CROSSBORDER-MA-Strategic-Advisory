"""Illustrative announcement-vintage transaction mechanics."""

from crossborder.model import RESEARCH, read_csv


def transaction_model(tables, model, tax, interest_rate):
    a = {row["name"]: float(row["value"]) for row in read_csv(RESEARCH / "deal_assumptions.csv")}
    max_leverage = next(float(row["value"]) for row in tables["standalone_assumptions"]
                        if row["name"] == "max_leverage")
    terms = {row["metric"]: float(row["value"]) for row in tables["terms"] if row["phase"] == "announcement"}
    purchase = terms["headline_equity"]
    uses = purchase + a["fees"]
    new_debt = uses * a["new_debt_share"]
    buyer_cash = uses - new_debt
    balance = max(tables["target_balance"], key=lambda row: row["end"])
    target_parent_equity = float(balance["parent_equity"])
    deferred_tax = (a["pp_and_e_step_up"] + a["intangible_step_up"]) * tax
    identifiable = (target_parent_equity - float(balance["goodwill"]) + a["pp_and_e_step_up"]
                    + a["intangible_step_up"] - deferred_tax)
    goodwill = purchase - identifiable
    extra_da = a["pp_and_e_step_up"] / a["pp_and_e_life"] + a["intangible_step_up"] / a["intangible_life"]
    scenario_rows = []
    synergy_pv = 0
    rate = model["valuation"]["wacc"]
    spot = a["fx_jpy_per_usd"]
    for index, (forecast, target, buyer, ramp, cost) in enumerate(zip(
        model["forecast"], model["target_statements"], model["buyer_forecast"], (.25, .60, .85, 1, 1),
        (a["integration_year_1"], a["integration_year_2"], 0, 0, 0), strict=True
    ), 1):
        repayment = min(new_debt, uses * a["new_debt_share"] * a["annual_amortization"])
        ending_debt = new_debt - repayment
        interest = (new_debt + ending_debt) / 2 * interest_rate
        savings = a["run_rate_synergy"] * ramp
        target_interest = target["interest"]
        before_synergy = target["pretax"] - cost - extra_da - interest - buyer_cash * a["buyer_cash_yield"]
        earnings = (before_synergy + savings) * (1 - tax)
        standalone_eps = buyer["diluted_eps"]
        combined_eps = standalone_eps + earnings * spot / buyer["diluted_shares_m"]
        ebitda = buyer["ebitda"] / spot + forecast["ebitda"] + savings
        combined_debt = buyer["debt"] / spot + target["closing_debt"] + ending_debt
        synergy_pv += (savings - cost) * (1 - tax) / (1 + rate) ** index
        scenario_rows.append(dict(year=forecast["year"], gross_synergy=savings, integration_cost=cost,
                                  synergy_ramp=ramp, additional_da=extra_da,
                                  opening_debt=new_debt, annual_repayment=repayment, ending_debt=ending_debt,
                                  new_debt_interest=interest, incremental_earnings=earnings,
                                  standalone_eps_jpy=standalone_eps, combined_eps_jpy=combined_eps,
                                  eps_accretion=combined_eps/standalone_eps-1,
                                  break_even_run_rate_synergy=max(0, -before_synergy/ramp),
                                  combined_ebitda=ebitda, combined_debt=combined_debt,
                                  gross_leverage=combined_debt / ebitda,
                                  ebitda_interest_coverage=ebitda / (buyer["interest"] / spot + target_interest + interest)))
        new_debt = ending_debt
    first = scenario_rows[0]
    debt_at_close = first["combined_debt"] + first["annual_repayment"] + model["target_statements"][0]["repayment"]
    leverage_headroom = max_leverage * first["combined_ebitda"] - (debt_at_close - first["opening_debt"])
    leverage_price = max(0, leverage_headroom / a["new_debt_share"] - a["fees"])
    annual_funding_cost = (a["new_debt_share"] * (1-a["annual_amortization"]/2) * interest_rate
                           + (1-a["new_debt_share"]) * a["buyer_cash_yield"])
    eps_price = max(0, (model["target_statements"][0]["pretax"] + first["gross_synergy"]
                       - first["integration_cost"] - extra_da) / annual_funding_cost - a["fees"])
    return {
        "deal_bridge": [dict(consideration=purchase, fees=a["fees"], uses=uses,
                             new_debt=scenario_rows[0]["opening_debt"], buyer_cash=buyer_cash,
                             identifiable_net_assets=identifiable, deferred_tax_liability=deferred_tax,
                             goodwill=goodwill, synergy_pv_5yr=synergy_pv,
                             max_price_leverage=leverage_price, max_price_eps=eps_price,
                             max_affordable_price=min(leverage_price, eps_price))],
        "deal_forecast": scenario_rows,
        "fx_sensitivity": [
            dict(spot_jpy_per_usd=fx, hedged_cash_cost_jpym=uses * (
                 spot * a["fx_hedged_share"] + fx * (1 - a["fx_hedged_share"])))
            for fx in (spot * .9, spot, spot * 1.1)
        ],
        "regulatory_cases": [
            dict(case="Close on base terms", time_years=0, modeled_synergy_pv=synergy_pv),
            dict(case="Close after one year", time_years=1, modeled_synergy_pv=synergy_pv / (1 + rate)),
            dict(case="No close", time_years=0, modeled_synergy_pv=0),
        ],
    }
