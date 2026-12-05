"""Calculate only multiples supported by dated market and financial inputs."""

from crossborder.model import CUTOFF


def comparable_rows(tables):
    results = []
    snapshots = {row["ticker"]:row for row in tables.get("peer_market_snapshot", [])}
    for peer in tables["peers"]:
        ticker = peer["ticker"]
        if ticker in snapshots:
            snapshot = snapshots[ticker]
            points = {row["period"]:row for row in tables["peer_ltm_points"] if row["ticker"] == ticker}

            def ltm(metric):
                return str(float(points["FY2022"][metric])+float(points["9M2023"][metric])-
                           float(points["9M2022"][metric]))

            peer = {**peer, "market_date":snapshot["market_date"], "market_source":snapshot["source"],
                    "share_count_date":snapshot["shares_date"], "balance_date":snapshot["balance_date"],
                    "share_price":snapshot["share_price"], "shares_m":snapshot["shares_m"],
                    "book_nci":float(snapshot["book_nci"]) if snapshot["book_nci"] else None,
                    "ev_basis":snapshot["definition"],
                    "net_debt":str(float(snapshot["current_debt"])+float(snapshot["long_debt"])-
                                   float(snapshot["cash"])-float(snapshot["short_investments"])),
                    "ltm_revenue":ltm("revenue"), "ltm_ebitda":str(float(ltm("ebit"))+float(ltm("da"))),
                    "ltm_earnings":ltm("net_income")}
        number = {key: float(peer[key]) if peer[key] else None for key in (
            "q3_revenue", "q3_earnings", "share_price", "shares_m", "net_debt", "ltm_revenue",
            "ltm_ebitda", "ltm_earnings")}
        price, shares = number["share_price"], number["shares_m"]
        if price is not None:
            market_date = peer.get("market_date", "")
            if market_date != "2023-12-15" or market_date > CUTOFF or not peer.get("market_source"):
                raise ValueError(f"{peer['ticker']} needs the common December 15 market date and a source")
        equity = price * shares if price is not None and shares is not None else None
        net_debt = number["net_debt"]
        ev = equity + net_debt if equity is not None and net_debt is not None else None
        book_nci = peer.get("book_nci")

        def multiple(numerator, denominator):
            return numerator / denominator if numerator is not None and denominator is not None and denominator > 0 else None

        results.append({
            **peer, "market_cap": equity, "enterprise_value": ev, "ev_revenue": multiple(ev, number["ltm_revenue"]),
            "ev_ebitda": multiple(ev, number["ltm_ebitda"]),
            "ev_ebitda_with_book_nci": multiple(ev + book_nci if ev is not None and book_nci is not None else None,
                                                number["ltm_ebitda"]),
            "pe": multiple(equity, number["ltm_earnings"]),
            "q3_net_margin": multiple(number["q3_earnings"], number["q3_revenue"]),
        })
    return results


def precedent_rows(tables):
    return [
        {**row, "observable_multiple": (
            float(row["reported_multiple"]) if row["reported_multiple"] else
            float(row["ev_usdm"]) / float(row["ebitda_usdm"]) if row["ev_usdm"] and row["ebitda_usdm"]
            else None
        )}
        for row in tables["precedents"]
    ]
