"""Linked research schedules in native currency."""

from crossborder.model import RESEARCH, read_csv


def standalone_model(tables, forecast, tax, historical_interest):
    a = {row["name"]: float(row["value"]) for row in read_csv(RESEARCH / "standalone_assumptions.csv")}
    opening = {key: float(value) for key, value in tables["target_opening"][0].items()
               if key not in {"end", "source", "currency"}}
    opening.update({key: float(value) for key, value in tables["target_balance"][-1].items()
                    if key not in {"end", "source", "currency", "basis"}})
    cash = opening["cash"]
    ppe = opening["ppe"]
    nwc = opening["receivables"] + opening["inventory"] - opening["payables_and_accruals"]
    other_assets = opening["assets"] - cash - ppe - opening["receivables"] - opening["inventory"]
    debt = opening["current_debt"] + opening["long_term_debt"]
    other_liabilities = opening["liabilities"] - debt - opening["payables_and_accruals"]
    retained = opening["retained_earnings"]
    other_equity = opening["equity"] - retained
    debt_rate = historical_interest / debt
    annual_repayment = debt * a["target_amortization"]
    target_rows = []
    for period in forecast:
        repayment = min(debt, annual_repayment)
        interest = (debt - repayment / 2) * debt_rate
        pretax = period["ebit"] - interest
        taxes = pretax * tax
        net = pretax - taxes
        dividend = max(net, 0) * a["target_payout"]
        cfo = net + period["da"] - period["change_nwc"]
        cfi = -period["capex"]
        cff = -repayment - dividend
        closing_cash = cash + cfo + cfi + cff
        ppe += period["capex"] - period["da"]
        nwc += period["change_nwc"]
        retained += net - dividend
        debt -= repayment
        # Net presentation keeps the forecast balance sheet tied to the modeled NWC movement.
        assets = closing_cash + ppe + nwc + other_assets
        liabilities = debt + other_liabilities
        equity = retained + other_equity
        target_rows.append(dict(
            year=period["year"], revenue=period["revenue"], ebitda=period["ebitda"],
            da=period["da"], ebit=period["ebit"], interest=interest, pretax=pretax,
            taxes=taxes, net_income=net, opening_cash=cash, cfo=cfo, cfi=cfi, cff=cff,
            closing_cash=closing_cash, ppe=ppe, nwc=nwc, other_assets=other_assets, assets=assets,
            closing_debt=debt, other_liabilities=other_liabilities, liabilities=liabilities,
            retained_earnings=retained, other_equity=other_equity, equity=equity,
            repayment=repayment, dividends=dividend, capex=period["capex"],
            change_nwc=period["change_nwc"], balance_check=assets-liabilities-equity,
        ))
        cash = closing_cash

    base = tables["buyer_guidance"][0]
    interim = tables["buyer_interim"][-1]
    buyer_position = tables["buyer_position"][-1]
    buyer_debt = float(interim["debt"])
    shares_m = float(buyer_position["diluted_shares_m"])
    buyer_rows = []
    for period in forecast:
        year = period["year"]
        revenue = float(base["revenue"]) * (1 + a["buyer_growth"]) ** (year - 2023)
        ebit = revenue * a["buyer_ebit_margin"]
        da = revenue * a["buyer_da_margin"]
        interest = buyer_debt * a["buyer_interest_rate"]
        pretax = ebit - interest
        attributable_net = pretax * (1-a["buyer_tax"]) * (1-a["buyer_nci_share"])
        buyer_rows.append(dict(year=year, fiscal_end=f"{year+1}-03-31", currency="JPYm", revenue=revenue,
                               ebit=ebit, da=da, ebitda=ebit+da, debt=buyer_debt, interest=interest,
                               net_income=attributable_net, diluted_shares_m=shares_m,
                               diluted_eps=attributable_net/shares_m))
    return {"target_statements": target_rows, "buyer_forecast": buyer_rows}
