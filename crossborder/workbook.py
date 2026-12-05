"""Generate the editable advisory workbook with independent Excel formulas."""

import re

import xlsxwriter
from xlsxwriter.utility import xl_col_to_name

from crossborder.model import ROOT, load_research

FILENAME = "CROSSBORDER_MA_Advisory_Model.xlsx"
SHEETS = ("Cover & Instructions", "Sources", "Assumptions", "Target Historical Financials",
          "Acquirer Historical Financials", "Income Statement", "Balance Sheet", "Cash Flow Statement",
          "Supporting Schedules", "DCF Valuation", "Trading Comparables", "Precedent Transactions",
          "Sources & Uses", "Purchase Price Allocation", "Merger Model", "Accretion & Dilution",
          "Synergies", "Debt Schedule", "FX Analysis", "Regulatory Scenarios", "Sensitivity Analysis",
          "Validation Checks", "Executive Summary")
PCT = "0.00%;(0.00%);0.00%"
NUM = "#,##0.00;(#,##0.00);–"
MULT = '0.00"x"'


def numeric(value):
    return float(value) if isinstance(value, str) and re.fullmatch(r"-?\d+(\.\d+)?", value) else value


def build_workbook(destination=None):
    destination = destination or ROOT / "outputs" / FILENAME
    tables = load_research()
    book = xlsxwriter.Workbook(destination)
    book.set_properties({"title": "CROSSBORDER | International M&A Transaction & Strategic Advisory",
                         "author": "CROSSBORDER Synthetic Demo"})
    navy, slate = "#10263E", "#53687F"
    base = {"font_name": "Aptos", "font_size": 10}
    title = book.add_format({**base, "font_size": 17, "bold": True, "font_color": navy})
    heading = book.add_format({**base, "bold": True, "bg_color": navy, "font_color": "#FFFFFF",
                               "text_wrap": True, "valign": "vcenter"})
    label = book.add_format({**base, "font_color": slate})
    warning = book.add_format({**base, "font_color": "#9C0006", "bg_color": "#FFC7CE"})
    formats = {
        (kind, style): book.add_format({**base, "font_color": color, "num_format": style,
                                        **({"bg_color": "#FFF8DF"} if kind == "input" else {})})
        for kind, color in (("input", "#0000CC"), ("formula", "#000000"), ("link", "#008040"))
        for style in (NUM, PCT, MULT, "0")
    }
    ws = {name: book.add_worksheet(name) for name in SHEETS}
    for name, sheet in ws.items():
        sheet.hide_gridlines(2)
        sheet.set_column("A:A", 2)
        sheet.set_column("B:B", 48 if name in ("Executive Summary", "Supporting Schedules",
                                               "Validation Checks", "Purchase Price Allocation") else 38)
        sheet.set_column("C:U", 17)
        sheet.set_row(1, 25)
        sheet.set_row(4, 29)
        sheet.write("B2", name, title)
        sheet.set_tab_color(navy if name in ("Executive Summary", "Cover & Instructions") else slate)
        sheet.set_landscape()
        sheet.fit_to_pages(1, 0)
        if name not in ("Cover & Instructions", "Executive Summary"):
            sheet.freeze_panes(5, 2)

    def set_cell(sheet, cell, value, style=NUM):
        if isinstance(value, str) and value.startswith("="):
            kind = "link" if "!" in value else "formula"
            ws[sheet].write_formula(cell, value, formats[kind, style])
        elif isinstance(value, (float, int)):
            ws[sheet].write_number(cell, value, formats["input", style])
        elif value is not None and value != "":
            ws[sheet].write_string(cell, str(value), label)

    def header(sheet, values):
        ws[sheet].write_row("B5", values, heading)

    def raw(sheet, rows, start=5):
        keys = list(rows[0])
        ws[sheet].write_row(start-1, 1, [key.replace("_", " ") for key in keys], heading)
        for row, item in enumerate(rows, start+1):
            for col, key in enumerate(keys, 1):
                value = item[key] if key == "ticker" else numeric(item[key])
                set_cell(sheet, f"{xl_col_to_name(col)}{row}", value)
        return start+1

    def ref(sheet, cell):
        return f"'{sheet}'!{cell}"

    cover = "Cover & Instructions"
    ws[cover].write("B4", "CROSSBORDER", title)
    for index, line in enumerate((
        "International M&A Transaction & Strategic Advisory",
        "Fictional Buyer acquisition of Fictional Target",
        "Announcement cutoff 18 Dec 2023. Review disclosures are labelled by source phase.",
        "Base case uses illustrative operating, financing and purchase accounting inputs.",
        "Default units USD millions, except JPY schedules, per-share values and stated multiples.",
        "Target calendar periods paired with buyer March fiscal periods as annual proxies.",
    ), 6):
        ws[cover].write(f"B{index}", line, label)
    ws[cover].write_url("B14", "internal:'Executive Summary'!B2", string="Open executive summary")
    ws[cover].write_url("B15", "internal:'Assumptions'!B2", string="Open editable assumptions")

    raw("Sources", tables["sources"])
    ws["Sources"].set_column("E:E", 52)
    ws["Sources"].set_column("F:F", 75)
    ws["Sources"].set_column("G:G", 64)
    assumption_rows = [row for key in ("assumptions", "deal_assumptions", "standalone_assumptions")
                       for row in tables[key]]
    assumption_rows += [{"name": f"ramp_{year}", "value": value, "unit": "decimal",
                         "rationale": "Illustrative synergy timing"} for year, value in
                        enumerate((.25, .60, .85, 1, 1), 1)]
    raw("Assumptions", assumption_rows)
    ws["Assumptions"].set_column("E:E", 78)
    assumption_map = {row["name"]: index for index, row in enumerate(assumption_rows, 6)}

    def a(name):
        return ref("Assumptions", f"$C${assumption_map[name]}")

    for name, row in assumption_map.items():
        item = assumption_rows[row-6]
        if item["unit"] == "decimal" and name != "beta":
            set_cell("Assumptions", f"C{row}", float(item["value"]), PCT)

    th, bh = "Target Historical Financials", "Acquirer Historical Financials"
    raw(th, tables["target_flows"])
    raw(th, tables["target_balance"], 13)
    raw(th, tables["target_cash_history"], 19)
    raw(th, tables["target_opening"], 27)
    raw(th, tables["target_income_detail"], 31)
    raw(bh, tables["buyer_flows"])
    raw(bh, tables["buyer_position"], 11)
    raw(bh, tables["buyer_cash_history"], 17)
    raw(bh, tables["buyer_interim"], 22)
    raw(bh, tables["buyer_guidance"], 28)
    announcement = [row for row in tables["terms"] if row["phase"] == "announcement"]
    terms_start = 8 + len(tables["sources"])
    raw("Sources", announcement, terms_start)
    terms = {row["metric"]: ref("Sources", f"$D${index}") for index, row in enumerate(announcement, terms_start + 1)}
    raw("Sources", [row for row in tables["terms"] if row["phase"] == "review"], terms_start + len(announcement) + 3)

    income, balance, cash, support = "Income Statement", "Balance Sheet", "Cash Flow Statement", "Supporting Schedules"
    debt, synergy, merger, eps = "Debt Schedule", "Synergies", "Merger Model", "Accretion & Dilution"
    dcf, fx, regulation, summary = "DCF Valuation", "FX Analysis", "Regulatory Scenarios", "Executive Summary"
    su, ppa, validation = "Sources & Uses", "Purchase Price Allocation", "Validation Checks"
    layouts = {
        income: ["Revenue", "EBITDA", "Depreciation and amortization", "EBIT", "Target interest expense",
                 "Pretax income", "Income taxes", "Net income"],
        balance: ["Cash", "Net PP&E", "Operating working capital, net", "Other assets", "Assets, net presentation",
                  "Debt", "Other liabilities, net presentation", "Liabilities", "Retained earnings",
                  "Other equity", "Equity", "Balance sheet difference"],
        cash: ["Opening unrestricted cash", "Net income", "Depreciation and amortization", "Change in working capital",
               "Operating cash flow", "Investing cash flow", "Financing cash flow", "Closing unrestricted cash"],
        support: ["Prior revenue", "Revenue growth", "EBITDA margin", "D&A / revenue", "Capex / revenue",
                  "Change in operating working capital", "Capital expenditures", "Target opening debt",
                  "Target debt repayment", "Target dividends", "Target implied historical interest rate",
                  "Buyer fiscal end", "Buyer revenue (JPYm)", "Buyer EBIT (JPYm)", "Buyer EBITDA (JPYm)",
                  "Buyer debt incl. leases (JPYm)", "Buyer interest (JPYm)", "Buyer attributable profit (JPYm)",
                  "Buyer diluted shares (millions)"],
        debt: ["Opening acquisition debt", "Scheduled repayment", "Ending acquisition debt", "Cash interest",
               "Combined gross debt (USDm)", "Combined EBITDA before integration (USDm)", "Gross leverage",
               "Combined cash interest (USDm)", "EBITDA interest coverage"],
        synergy: ["Realization ramp", "Operating synergy", "Integration cost", "Net synergy after tax", "PV of net synergy"],
        merger: ["Target pretax profit", "Operating synergy", "Integration cost", "Incremental depreciation and amortization",
                 "New debt interest", "Foregone buyer interest", "Incremental pretax profit", "Incremental net income",
                 "Break-even annual run-rate synergy"],
        eps: ["Buyer standalone profit (JPYm)", "Incremental net income (JPYm)", "Combined profit (JPYm)",
              "Diluted shares (millions)", "Standalone EPS (JPY)", "Combined EPS (JPY)", "Accretion / dilution"],
        dcf: ["EBIT", "NOPAT", "Depreciation and amortization", "Capital expenditures", "Change in working capital",
              "Unlevered free cash flow", "Discount period", "PV of unlevered cash flow"],
    }
    for sheet, names in layouts.items():
        header(sheet, ["USD millions unless noted", *[f"{year}E" for year in range(2024, 2029)]])
        for row, name in enumerate(names, 6):
            set_cell(sheet, f"B{row}", name)

    def scalar(sheet, rows):
        header(sheet, ["Metric", "Value"])
        for row, (name, formula, style) in enumerate(rows, 6):
            set_cell(sheet, f"B{row}", name)
            set_cell(sheet, f"C{row}", formula, style)

    scalar(su, [
        ("Equity consideration", "=" + terms["headline_equity"], NUM),
        ("Transaction and financing fees", "=" + a("fees"), NUM),
        ("Total uses", "=SUM(C6:C7)", NUM),
        ("New acquisition debt", f"=C8*{a('new_debt_share')}", NUM),
        ("Buyer cash funding", "=C8-C9", NUM),
        ("Total sources", "=SUM(C9:C10)", NUM),
        ("Sources less uses", "=C11-C8", NUM),
        ("Dec. 15 close (USD/share)", "=" + terms["december_15_share_close"], NUM),
        ("Offer (USD/share)", "=" + terms["offer"], NUM),
        ("Offer premium", "=C14/C13-1", PCT),
    ])
    scalar(ppa, [
        ("Target parent book equity", "=" + ref(th, "L16"), NUM),
        ("Legacy goodwill", "=" + ref(th, "M16"), NUM),
        ("PP&E step-up", "=" + a("pp_and_e_step_up"), NUM),
        ("Identifiable finite-lived intangibles", "=" + a("intangible_step_up"), NUM),
        ("Deferred tax liability", f"=SUM(C8:C9)*{a('tax')}", NUM),
        ("Identifiable net assets", "=C6-C7+C8+C9-C10", NUM),
        ("Modeled new goodwill", f"={ref(su, 'C6')}-C11", NUM),
        ("Annual incremental D&A", f"=C8/{a('pp_and_e_life')}+C9/{a('intangible_life')}", NUM),
    ])

    def ltm(col):
        return f"{ref(th, col+'8')}+{ref(th, col+'10')}-{ref(th, col+'9')}"

    for year_index in range(5):
        c = xl_col_to_name(year_index+2)
        prior = xl_col_to_name(year_index+1)
        first = year_index == 0
        def r(sheet, row):
            return ref(sheet, f"{c}{row}")

        def prior_ref(sheet, row):
            return ref(sheet, f"{prior}{row}")

        formulas = {
            income: [f"{r(support,6)}*(1+{r(support,7)})", f"{c}6*{r(support,8)}",
                     f"{c}6*{r(support,9)}", f"{c}7-{c}8",
                     f"({r(support,13)}-{r(support,14)}/2)*{r(support,16)}",
                     f"{c}9-{c}10", f"{c}11*{a('tax')}", f"{c}11-{c}12"],
            balance: [r(cash,13),
                      f"{ref(th,'H28') if first else prior+'7'}+{r(support,12)}-{r(income,8)}",
                      f"{ref(th,'E28')}+{ref(th,'F28')}-{ref(th,'G28')}+{r(support,11)}" if first
                      else f"{prior}8+{r(support,11)}",
                      f"{ref(th,'G16')}-{ref(th,'F16')}-{ref(th,'H28')}-{ref(th,'E28')}-{ref(th,'F28')}"
                      if first else f"{prior}9",
                      f"SUM({c}6:{c}9)", f"{r(support,13)}-{r(support,14)}",
                      f"{ref(th,'H16')}-{ref(th,'J16')}-{ref(th,'K16')}-{ref(th,'G28')}"
                      if first else f"{prior}12",
                      f"SUM({c}11:{c}12)",
                      f"{ref(th,'I28') if first else prior+'14'}+{r(income,13)}-{r(support,15)}",
                      f"{ref(th,'I16')}-{ref(th,'I28')}" if first else f"{prior}15",
                      f"SUM({c}14:{c}15)", f"{c}10-{c}13-{c}16"],
            cash: [ref(th,"F16") if first else f"{prior}13", r(income,13), r(income,8),
                   r(support,11), f"{c}7+{c}8-{c}9", f"-{r(support,12)}",
                   f"-{r(support,14)}-{r(support,15)}", f"{c}6+SUM({c}10:{c}12)"],
            support: [ltm("H") if first else prior_ref(income,6), a("growth"), a("margin"), a("da"), a("capex"),
                      f"({r(income,6)}-{c}6)*{a('nwc')}", f"{r(income,6)}*{c}10",
                      f"{ref(th,'J16')}+{ref(th,'K16')}" if first else prior_ref(balance,11),
                      f"MIN({c}13,$C$13*{a('target_amortization')})",
                      f"MAX({r(income,13)},0)*{a('target_payout')}", f"({ltm('K')})/$C$13",
                      f'TEXT(DATE({2025+year_index},3,31),"yyyy-mm-dd")',
                      f"{ref(bh,'F29')}*(1+{a('buyer_growth')})^({year_index+1})",
                      f"{c}18*{a('buyer_ebit_margin')}", f"{c}19+{c}18*{a('buyer_da_margin')}", ref(bh,"Q24"),
                      f"{c}21*{a('buyer_interest_rate')}",
                      f"({c}19-{c}22)*(1-{a('buyer_tax')})*(1-{a('buyer_nci_share')})", ref(bh,"M13")],
            debt: [ref(su,"C9") if first else f"{prior}8", f"MIN({c}6,$C$6*{a('annual_amortization')})",
                   f"{c}6-{c}7", f"AVERAGE({c}6,{c}8)*{a('cost_debt')}",
                   f"{r(support,21)}/{a('fx_jpy_per_usd')}+{r(balance,11)}+{c}8",
                   f"{r(support,20)}/{a('fx_jpy_per_usd')}+{r(income,7)}+{r(synergy,7)}",
                   f"{c}10/{c}11", f"{r(support,22)}/{a('fx_jpy_per_usd')}+{r(income,10)}+{c}9",
                   f"{c}11/{c}13"],
            synergy: [a(f"ramp_{year_index+1}"), f"{c}6*{a('run_rate_synergy')}",
                      a(f"integration_year_{year_index+1}") if year_index < 2 else "0",
                      f"({c}7-{c}8)*(1-{a('tax')})", f"{c}9/(1+{ref(dcf,'$C$16')})^{year_index+1}"],
            merger: [r(income,11), r(synergy,7), r(synergy,8), ref(ppa,"$C$13"), r(debt,9),
                     f"{ref(su,'$C$10')}*{a('buyer_cash_yield')}", f"{c}6+{c}7-SUM({c}8:{c}11)",
                     f"{c}12*(1-{a('tax')})", f"MAX(0,({c}7-{c}12)/{r(synergy,6)})"],
            eps: [r(support,23), f"{r(merger,13)}*{a('fx_jpy_per_usd')}", f"SUM({c}6:{c}7)", r(support,24),
                  f"{c}6/{c}9", f"{c}8/{c}9", f"{c}11/{c}10-1"],
            dcf: [r(income,9), f"{c}6*(1-{a('tax')})", r(income,8), r(support,12), r(support,11),
                  f"{c}7+{c}8-{c}9-{c}10", str(year_index+1), f"{c}11/(1+$C$16)^{c}12"],
        }
        for sheet, entries in formulas.items():
            for row, formula in enumerate(entries, 6):
                style = PCT if ((sheet == eps and row == 12) or (sheet == synergy and row == 6)
                                or (sheet == support and row in (7,8,9,10,16))) else NUM
                if sheet == debt and row in (12, 14):
                    style = MULT
                set_cell(sheet, f"{c}{row}", "=" + formula, style)

    for row, name, formula, style in (
        (16, "WACC", f"=({a('risk_free')}+{a('beta')}*{a('erp')})*(1-{a('debt_weight')})+"
         f"{a('cost_debt')}*(1-{a('tax')})*{a('debt_weight')}", PCT),
        (17, "Terminal growth", "=" + a("terminal_growth"), PCT),
        (18, "Explicit cash flow PV", "=SUM(C13:G13)", NUM),
        (19, "Terminal value PV", '=IF(C16>C17,G11*(1+C17)/(C16-C17)/(1+C16)^G12,"n.a.")', NUM),
        (20, "Enterprise value", '=IF(ISNUMBER(C19),C18+C19,"n.a.")', NUM),
        (21, "Cash", "=" + ref(th,"F16"), NUM),
        (22, "Debt", f"={ref(th,'J16')}+{ref(th,'K16')}", NUM),
        (23, "Equity value", '=IF(ISNUMBER(C20),C20+C21-C22,"n.a.")', NUM),
    ):
        set_cell(dcf, f"B{row}", name)
        set_cell(dcf, f"C{row}", formula, style)

    header(fx, ["Cash funding currency", "JPY/USD", "Hedged total JPYm"])
    for row, (name, factor) in enumerate((("Yen strengthens", .9), ("Base", 1), ("Yen weakens", 1.1)), 6):
        set_cell(fx, f"B{row}", name)
        set_cell(fx, f"C{row}", f"={a('fx_jpy_per_usd')}*{factor}")
        set_cell(fx, f"D{row}", f"={ref(su,'C8')}*({a('fx_jpy_per_usd')}*{a('fx_hedged_share')}+C{row}*(1-{a('fx_hedged_share')}))")
    header(regulation, ["Regulatory case", "Delay (years)", "Synergy PV (USDm)"])
    for row, name, years in ((6,"Base completion",0),(7,"Delayed completion",1),(8,"No completion",0)):
        set_cell(regulation, f"B{row}", name)
        set_cell(regulation, f"C{row}", years, "0")
        set_cell(regulation, f"D{row}", f"=SUM({ref(synergy,'C10:G10')})/(1+{ref(dcf,'C16')})^C{row}" if row < 8 else "=0")

    sensitivity = "Sensitivity Analysis"
    header(sensitivity, ["WACC / terminal growth"])
    for column, change in enumerate((-.01,-.005,0,.005,.01), 2):
        col = xl_col_to_name(column)
        set_cell(sensitivity, f"{col}5", f"={ref(dcf,'C17')}+({change})", PCT)
    for row, change in enumerate((-.02,-.01,0,.01,.02), 6):
        set_cell(sensitivity, f"B{row}", f"={ref(dcf,'C16')}+({change})", PCT)
        for column in range(2, 7):
            col = xl_col_to_name(column)
            set_cell(sensitivity, f"{col}{row}",
                     f'=IF($B{row}>{col}$5,NPV($B{row},{ref(dcf,"C11:G11")})+'
                     f'{ref(dcf,"G11")}*(1+{col}$5)/($B{row}-{col}$5)/(1+$B{row})^5,"n.a.")')
    ws[sensitivity].conditional_format("C6:G10", {"type": "3_color_scale"})

    peer = "Trading Comparables"
    raw(peer, [{key:value for key,value in row.items() if key != "market_source"} for row in tables["peers"]])
    raw(peer, tables["peer_ltm_points"], 14)
    market_start = 16 + len(tables["peer_ltm_points"])
    raw(peer, tables["peer_market_snapshot"], market_start)
    peer_rows = {item["ticker"]:index for index, item in enumerate(tables["peers"], 6)}
    ltm_rows = {(item["ticker"], item["period"]):index
                for index, item in enumerate(tables["peer_ltm_points"], 15)}
    for index, snapshot in enumerate(tables["peer_market_snapshot"], market_start+1):
        ticker = snapshot["ticker"]
        row = peer_rows[ticker]
        annual, prior_9m, current_9m = (ltm_rows[ticker, period] for period in ("FY2022","9M2022","9M2023"))
        for col, expression in {
            "J":f"D{index}", "K":f"G{index}", "L":f"J{index}+K{index}-L{index}-M{index}",
            "M":f"E{annual}+E{current_9m}-E{prior_9m}",
            "N":f"SUM(F{annual}:G{annual})+SUM(F{current_9m}:G{current_9m})-SUM(F{prior_9m}:G{prior_9m})",
            "O":f"H{annual}+H{current_9m}-H{prior_9m}", "Q":f"C{index}", "W":f"E{index}",
        }.items():
            set_cell(peer, f"{col}{row}", "=" + expression)
    ws[peer].write("W5", "Market price source", heading)
    ws[peer].set_column("W:W", 44)
    ws[peer].write_row("X5", ["Market cap (native M)", "Book NCI", "EV / EBITDA incl. book NCI"], heading)
    ws[peer].set_column("X:Z", 20)
    for col, name in enumerate(("Q3 net margin", "EV", "EV / Revenue", "EV / EBITDA", "P / E"), 17):
        ws[peer].write(4, col, name, heading)
    for row, item in enumerate(tables["peers"], 6):
        if item["market_source"]:
            set_cell(peer, f"W{row}", item["market_source"])
        market_gate = f'AND(OR(Q{row}="2023-12-15",Q{row}=DATE(2023,12,15)),W{row}<>"")'
        for col, formula, style in (
            ("R", f'=IF(AND(ISNUMBER(H{row}),H{row}>0,ISNUMBER(I{row})),I{row}/H{row},"n.a.")', PCT),
            ("S", f'=IF(AND({market_gate},COUNT(J{row}:L{row})=3),J{row}*K{row}+L{row},"n.a.")', NUM),
            ("T", f'=IF(AND(ISNUMBER(S{row}),M{row}>0),S{row}/M{row},"n.a.")', MULT),
            ("U", f'=IF(AND(ISNUMBER(S{row}),N{row}>0),S{row}/N{row},"n.a.")', MULT),
            ("V", f'=IF(AND({market_gate},COUNT(J{row}:K{row})=2,O{row}>0),J{row}*K{row}/O{row},"n.a.")', MULT),
            ("X", f'=IF(AND({market_gate},COUNT(J{row}:K{row})=2),J{row}*K{row},"n.a.")', NUM),
            ("Z", f'=IF(AND(ISNUMBER(S{row}),ISNUMBER(Y{row}),N{row}>0),(S{row}+Y{row})/N{row},"n.a.")', MULT),
        ):
            set_cell(peer, f"{col}{row}", formula, style)
    ws[peer].set_column("P:P", 77)
    ws[peer].set_column("V:V", 17)
    for index, snapshot in enumerate(tables["peer_market_snapshot"], market_start+1):
        if snapshot["book_nci"]:
            set_cell(peer, f"Y{peer_rows[snapshot['ticker']]}", f"=N{index}")
    stats_start = market_start + len(tables["peer_market_snapshot"]) + 3
    ws[peer].write_row(f"B{stats_start}", ["Metric", "Observations", "Q1", "Median", "Q3",
                                         "Target EV Q1", "Target EV median", "Target EV Q3"], heading)
    for index, (name,col,target_column) in enumerate((
        ("EV / Revenue","T","H"),("EV / EBITDA","U","I"),("P / E","V","M")
    ), stats_start+1):
        set_cell(peer, f"B{index}", name)
        data = f"{col}6:{col}10"
        set_cell(peer, f"C{index}", f"=COUNT({data})", "0")
        multiple = {"D":.25,"E":.50,"F":.75}
        for out, ratio, pct in zip("GHI",multiple,multiple.values(),strict=True):
            set_cell(peer, f"{ratio}{index}", f'=IF(C{index}>=4,PERCENTILE({data},{pct}),"n.a.")', MULT)
            target_amount = ltm(target_column)
            if col == "U":
                target_amount += "+" + ltm("J")
            net_debt = f"+{ref(dcf,'C30')}" if col == "V" else ""
            set_cell(peer, f"{out}{index}",
                     f'=IF(ISNUMBER({ratio}{index}),{ratio}{index}*({target_amount}){net_debt},"n.a.")')
    precedent = "Precedent Transactions"
    raw(precedent, tables["precedents"])
    ws[precedent].set_column("K:K", 84)
    ws[precedent].write("M5", "Calculated / reported multiple", heading)
    ws[precedent].set_column("M:M", 23)
    ws[precedent].set_column("L:L", 22)
    for row, item in enumerate(tables["precedents"], 6):
        set_cell(precedent, f"M{row}", f'=IF(ISNUMBER(J{row}),J{row},IF(AND(ISNUMBER(H{row}),I{row}>0),H{row}/I{row},"n.a."))', MULT)
    ws[precedent].set_column("L:L", 57)

    ws[dcf].write("B26", "Transaction enterprise value bridge (USDm)", heading)
    for row, caption, expression in (
        (27,"Precise announced equity",terms["precise_equity"]),
        (28,"Precise announced EV",terms["precise_ev"]),
        (29,"Implied announcement EV adjustment","C28-C27"),
        (30,"September carrying debt less cash","C22-C21"),
        (31,"Rebased transaction EV","C27+C30"),
        (32,"Rounded headline EV less standalone EV",terms["headline_ev"]+"-C20"),
        (33,"Rebased EV less standalone EV","C31-C20"),
        (34,"Residual gap after explicit synergy PV",f"C33-{ref(synergy,'D15')}"),
        (35,"Residual gap after perpetual synergy PV",f"C33-{ref(synergy,'E15')}"),
    ):
        set_cell(dcf, f"B{row}", caption)
        set_cell(dcf, f"C{row}", "=" + expression)

    ws[synergy].write_row("B13", ["Discount rate", "Integration PV", "Five-year PV", "Perpetual PV",
                                  "Break-even five-year run rate", "Break-even perpetual run rate"], heading)
    ws[synergy].set_row(12, 29)
    for row, rate in enumerate((.07, "=" + ref(dcf,"C16"), .10, .12), 14):
        set_cell(synergy, f"B{row}", rate, PCT)
        integration = "+".join(f"{col}8/(1+B{row})^{period}" for period, col in enumerate("CDEFG",1))
        ramp = "+".join(f"{col}6/(1+B{row})^{period}" for period, col in enumerate("CDEFG",1))
        set_cell(synergy, f"C{row}", f"=({integration})*(1-{a('tax')})")
        set_cell(synergy, f"H{row}", f"=({ramp})*(1-{a('tax')})")
        set_cell(synergy, f"I{row}", f"=H{row}+(1-{a('tax')})/B{row}/(1+B{row})^5")
        set_cell(synergy, f"D{row}", f"={a('run_rate_synergy')}*H{row}-C{row}")
        set_cell(synergy, f"E{row}", f"={a('run_rate_synergy')}*I{row}-C{row}")
        set_cell(synergy, f"F{row}", f"=({ref(dcf,'C33')}+C{row})/H{row}")
        set_cell(synergy, f"G{row}", f"=({ref(dcf,'C33')}+C{row})/I{row}")
    ws[synergy].write("H13", "Explicit PV factor", heading)
    ws[synergy].write("I13", "Perpetual PV factor", heading)

    ws[sensitivity].write_row("B13", ["EBITDA margin", "Capex / revenue", "Terminal growth", "EV (USDm)",
                                       "Rebased gap (USDm)"], heading)
    row = 14
    for margin in (.10, "=" + a("margin"), .14):
        for capex in (.06, "=" + a("capex"), .08):
            for growth in (.01, "=" + a("terminal_growth"), .03):
                for column, value in zip("BCD",(margin,capex,growth),strict=True):
                    set_cell(sensitivity, f"{column}{row}", value, PCT)
                annual_fcfs = [
                    f"(({ref(income,col+'6')}*(B{row}-{a('da')}))*(1-{a('tax')})+"
                    f"{ref(income,col+'8')}-{ref(income,col+'6')}*C{row}-{ref(support,col+'11')})"
                    for col in "CDEFG"]
                w = ref(dcf,"$C$16")
                explicit = "+".join(f"{flow}/(1+{w})^{period}" for period, flow in enumerate(annual_fcfs,1))
                set_cell(sensitivity, f"E{row}", f'=IF({w}>D{row},{explicit}+'
                         f'{annual_fcfs[-1]}*(1+D{row})/({w}-D{row})/(1+{w})^5,"n.a.")')
                set_cell(sensitivity, f"F{row}", f'=IF(ISNUMBER(E{row}),{ref(dcf,"C31")}-E{row},"n.a.")')
                row += 1

    scalar(summary, [
        ("Offer (USD/share)", f"={ref(su,'C14')}", NUM),
        ("Calculated premium", f"={ref(su,'C15')}", PCT),
        ("Announced enterprise value (USDm)", "=" + terms["headline_ev"], NUM),
        ("Standalone enterprise value (USDm)", f"={ref(dcf,'C20')}", NUM),
        ("Standalone equity value (USDm)", f"={ref(dcf,'C23')}", NUM),
        ("WACC", f"={ref(dcf,'C16')}", PCT),
        ("Year-one accretion", f"={ref(eps,'C12')}", PCT),
        ("Year-one gross leverage", f"={ref(debt,'C12')}", MULT),
        ("Year-one coverage", f"={ref(debt,'C14')}", MULT),
        ("Five-year synergy PV (USDm)", f"=SUM({ref(synergy,'C10:G10')})", NUM),
        ("Illustrative goodwill (USDm)", f"={ref(ppa,'C12')}", NUM),
        ("Break-even run-rate synergy (USDm)", f"={ref(merger,'C14')}", NUM),
        ("Leverage-constrained price (USDm)", f"=MAX(0,({a('max_leverage')}*{ref(debt,'C11')}-"
         f"{ref(support,'C21')}/{a('fx_jpy_per_usd')}-{ref(support,'C13')})/{a('new_debt_share')}-{ref(su,'C7')})", NUM),
        ("EPS-constrained price (USDm)", f"=MAX(0,({ref(merger,'C6')}+{ref(merger,'C7')}-"
         f"{ref(merger,'C8')}-{ref(merger,'C9')})/({a('new_debt_share')}*(1-{a('annual_amortization')}/2)*"
         f"{a('cost_debt')}+(1-{a('new_debt_share')})*{a('buyer_cash_yield')})-{ref(su,'C7')})", NUM),
        ("Modeled maximum price (USDm)", "=MIN(C18:C19)", NUM),
    ])
    scalar(validation, [
        ("Sources and uses", f"={ref(su,'C12')}", NUM),
        ("Goodwill bridge", f"={ref(su,'C6')}-{ref(ppa,'C11')}-{ref(ppa,'C12')}", NUM),
        ("Sensitivity center versus DCF", f"={ref(sensitivity,'E8')}-{ref(dcf,'C20')}", NUM),
        ("Maximum absolute BS difference", "=MAX(" + ",".join(f"ABS({ref(balance,c+'17')})" for c in "CDEFG") + ")", NUM),
        ("EPS accretion bridge", f"={ref(eps,'C11')}/{ref(eps,'C10')}-1-{ref(eps,'C12')}", NUM),
        ("Regulatory base synergy tie", f"={ref(regulation,'D6')}-{ref(summary,'C15')}", NUM),
        ("Year one ending cash tie", f"={ref(cash,'C13')}-{ref(balance,'C6')}", NUM),
    ])
    ws[validation].conditional_format("C6:C12", {"type":"formula", "criteria":"=ABS(C6)>0.000001", "format":warning})
    chart = book.add_chart({"type":"line"})
    chart.add_series({"name":"UFCF", "categories":[dcf,4,2,4,6], "values":[dcf,10,2,10,6],
                      "line":{"color":navy,"width":2.5}})
    chart.set_title({"name":"Standalone free cash flow (USDm)"})
    chart.set_legend({"none":True})
    ws[summary].insert_chart("E6", chart)
    book.close()
    return destination


if __name__ == "__main__":
    print(build_workbook())
