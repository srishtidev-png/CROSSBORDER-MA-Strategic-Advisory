"""Publication valuation bridges and sensitivity on the announcement information set."""

from crossborder.model import dcf, forecast


def quantile(values, p):
    """Inclusive linear interpolation, matching Excel PERCENTILE.INC."""
    ordered = sorted(values)
    position = p * (len(ordered) - 1)
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    return ordered[lower] + (position - lower) * (ordered[upper] - ordered[lower])


def valuation_audit(model, terms, assumptions):
    v = model["valuation"]
    net_debt = v["debt"] - v["cash"]
    precise_ev = terms["precise_ev"]
    precise_equity = terms["precise_equity"]
    normalized_ev = precise_equity + net_debt
    equity_gap = precise_equity - v["equity_value"]
    deal = model["deal_forecast"]
    tax = assumptions["tax"]
    rate = v["wacc"]
    run_rate = deal[-1]["gross_synergy"]

    def synergy_at(discount_rate):
        factor = sum(row["synergy_ramp"]*(1-tax)/(1+discount_rate)**period
                     for period, row in enumerate(deal, 1))
        integration_pv = sum(row["integration_cost"]*(1-tax)/(1+discount_rate)**period
                             for period, row in enumerate(deal, 1))
        terminal_factor = (1-tax)/discount_rate/(1+discount_rate)**len(deal)
        return dict(
            discount_rate=discount_rate, integration_pv=integration_pv,
            five_year_synergy_pv=run_rate*factor-integration_pv,
            perpetual_synergy_pv=run_rate*(factor+terminal_factor)-integration_pv,
            break_even_five_year_run_rate=(equity_gap+integration_pv)/factor,
            break_even_perpetual_run_rate=(equity_gap+integration_pv)/(factor+terminal_factor),
        )

    scenarios = [synergy_at(discount_rate) for discount_rate in (.07, rate, .10, .12)]
    base = scenarios[1]
    bridge = dict(
        standalone_ev=v["enterprise_value"], standalone_equity=v["equity_value"],
        disclosed_rounded_ev=terms["headline_ev"], disclosed_precise_ev=precise_ev,
        disclosed_equity=precise_equity, headline_implied_ev_adjustment=precise_ev-precise_equity,
        september_net_debt=net_debt, normalized_transaction_ev=normalized_ev,
        headline_gap=terms["headline_ev"]-v["enterprise_value"], normalized_gap=equity_gap,
        gap_after_five_year_synergies=equity_gap-base["five_year_synergy_pv"],
        gap_after_perpetual_synergies=equity_gap-base["perpetual_synergy_pv"],
    )
    operating_cases = []
    for margin in (.10, assumptions["margin"], .14):
        for capex in (.06, assumptions["capex"], .08):
            cashflows = forecast(model["history"]["revenue"], {**assumptions, "margin":margin, "capex":capex})
            for growth in (.01, assumptions["terminal_growth"], .03):
                implied = dcf(cashflows, rate, growth)["enterprise_value"]
                operating_cases.append(dict(margin=margin, capex=capex, growth=growth, enterprise_value=implied,
                                            normalized_transaction_gap=normalized_ev-implied))
    peer_ranges = []
    for metric, target_metric in (("ev_revenue","revenue"), ("ev_ebitda","ebitda"), ("pe","net_income")):
        multiples = [row[metric] for row in model["trading_comparables"] if row[metric] is not None]
        if len(multiples) < 4:
            continue
        for name, probability in (("Q1",.25), ("Median",.5), ("Q3",.75)):
            multiple = quantile(multiples, probability)
            implied = multiple * model["history"][target_metric]
            peer_ranges.append(dict(metric=metric, percentile=name, observations=len(multiples), multiple=multiple,
                                    implied_ev=implied+net_debt if metric == "pe" else implied,
                                    implied_equity=implied if metric == "pe" else implied-net_debt))
    return dict(valuation_bridge=[bridge], synergy_break_even=scenarios,
                through_cycle=operating_cases, peer_valuation_ranges=peer_ranges)
