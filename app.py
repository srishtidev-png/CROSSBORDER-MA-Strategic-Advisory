"""CROSSBORDER research dashboard."""

from tempfile import TemporaryDirectory

import altair as alt
import pandas as pd
import streamlit as st

from crossborder.model import ROOT, dcf, load_research, run_model

st.set_page_config(page_title="CROSSBORDER", layout="wide", initial_sidebar_state="expanded")
st.markdown(
    """<style>
    .block-container {max-width: 1210px; padding-top: 2.6rem;}
    h1, h2, h3 {color:#112942;}
    [data-testid="stMetric"] {border-top: 3px solid #32638d; padding: .7rem .6rem;}
    [data-testid="stSidebar"] {background:#edf2f7;}
    </style>""",
    unsafe_allow_html=True,
)


@st.cache_data
def model_data(mode):
    return run_model(mode)


@st.cache_data
def evidence():
    return load_research()


@st.cache_data(show_spinner=False)
def downloadable(name):
    from crossborder.build import build
    from crossborder.pitchbook import build_pitchbook
    from crossborder.workbook import build_workbook

    path = ROOT / "outputs" / name
    if path.exists():
        return path.read_bytes(), False
    path.parent.mkdir(exist_ok=True)
    if name.endswith(".sqlite"):
        build("demo" if "demo" in name else "research")
    elif name.endswith(".xlsx"):
        with TemporaryDirectory() as scratch:
            temporary_path = type(path)(scratch) / name
            build_workbook(temporary_path)
            return temporary_path.read_bytes(), True
    else:
        build_pitchbook(path)
    return path.read_bytes(), False


def grid(rows, fields=None):
    frame = pd.DataFrame(rows)
    if fields:
        frame = frame[list(fields)]
    frame = frame.rename(columns=lambda name: name.replace("_", " ").capitalize())
    st.dataframe(frame, hide_index=True, width="stretch")


def cards(metrics):
    columns = st.columns(len(metrics))
    for column, (label, value) in zip(columns, metrics, strict=True):
        column.metric(label, value)


st.sidebar.title("CROSSBORDER")
mode = st.sidebar.radio("Information set", ["Synthetic merger case", "Post-announcement review", "Synthetic offline demo"])
pages = ("Transaction overview", "Company financials", "Valuation", "Comparables", "Merger consequences",
         "Financing", "Synergies", "Regulatory risk", "Downloads")
page = st.sidebar.radio("Research pages", pages)
st.title(page)
st.caption("Synthetic-only release. All issuers, transactions and data are fictional.")
st.caption("CROSSBORDER • International M&A Transaction & Strategic Advisory")

if mode == "Synthetic offline demo":
    st.warning("Synthetic offline demo. All issuer and transaction data are excluded.")
    model = model_data("demo")
    if page in {"Transaction overview", "Company financials", "Valuation"}:
        valuation = model["valuation"]
        cards([("Enterprise value · USDm", f"{valuation['enterprise_value']:,.0f}"),
               ("WACC", f"{valuation['wacc']:.2%}")])
        grid(model["forecast"])
    elif page == "Downloads":
        name = "crossborder_demo.sqlite"
        content, _ = downloadable(name)
        st.download_button("Synthetic SQLite database", content, name)
    else:
        st.info("The synthetic fixture covers the standalone operating model and DCF.")
    st.stop()

tables = evidence()
if mode == "Post-announcement review":
    st.info("Post-announcement review • Subsequent disclosures and actual outcomes.")
    if page in {"Transaction overview", "Regulatory risk"}:
        grid([row for row in tables["timeline"] if row["phase"] == "review"])
    if page in {"Transaction overview", "Merger consequences", "Financing", "Comparables", "Valuation"}:
        grid([row for row in tables["terms"] if row["phase"] == "review"])
    with st.expander("Synthetic provenance"):
        grid([row for row in tables["sources"] if row["phase"] == "review"])
    if page != "Downloads":
        st.stop()

model = model_data("research")
v = model["valuation"]
bridge = model["deal_bridge"][0]
if mode == "Synthetic merger case":
    st.caption("Synthetic information cutoff 18 December 2023 • Forecasts and scenarios are illustrative")

if page == "Transaction overview":
    terms = model["premium"][0]
    cards([("Cash offer per share", f"${terms['offer']:.2f}"),
           ("Premium to December 15 close", f"{terms['premium']:.1%}"),
           ("Announced enterprise value", f"${float(next(row['value'] for row in tables['terms'] if row['metric'] == 'headline_ev'))/1000:.2f}bn" )])
    grid([row for row in tables["terms"] if row["phase"] == "announcement"])
    with st.expander("Announcement source register"):
        grid([row for row in tables["sources"] if row["phase"] == "announcement"])
elif page == "Company financials":
    target, buyer = st.tabs(["Fictional Target · US GAAP · USDm", "Fictional Buyer · IFRS · JPYm"])
    with target:
        st.subheader("Integrated standalone forecasts")
        grid(model["target_statements"])
        st.subheader("Reported financial extracts")
        for key in ("target_income_detail", "target_balance", "target_cash_history"):
            grid(tables[key])
    with buyer:
        st.subheader("Standalone forecasts and reported financial extracts")
        grid(model["buyer_forecast"])
        for key in ("buyer_flows", "buyer_position", "buyer_cash_history", "buyer_interim", "buyer_guidance"):
            grid(tables[key])
elif page == "Valuation":
    cards([("Standalone EV · USDm", f"{v['enterprise_value']:,.0f}"),
           ("Standalone equity value · USDm", f"{v['equity_value']:,.0f}"),
           ("WACC", f"{v['wacc']:.2%}")])
    left, right = st.columns(2)
    selected_wacc = left.slider("Scenario WACC (%)", 5.0, 18.0, v["wacc"]*100, .05)
    selected_growth = right.slider("Scenario perpetual growth (%)", -2.0, 4.0, v["growth"]*100, .05)
    scenario = dcf(model["forecast"], selected_wacc/100, selected_growth/100)
    st.metric("Scenario enterprise value · USDm", f"{scenario['enterprise_value']:,.0f}")
    frame = pd.DataFrame(model["sensitivity"])
    frame["wacc"] = frame["wacc"].map(lambda rate: f"{rate:.2%}")
    frame["terminal_growth"] = frame["terminal_growth"].map(lambda rate: f"{rate:.1%}")
    st.dataframe(frame.pivot(index="wacc", columns="terminal_growth", values="enterprise_value"),
                 width="stretch")
    ev_line = model["valuation_bridge"][0]
    st.subheader("Enterprise value ranges")
    metrics = {"ev_revenue":"Trading EV / revenue", "ev_ebitda":"Trading EV / EBITDA",
               "pe":"Trading P / E, converted to EV"}
    ranges = [{"method":"DCF sensitivity", "low":min(row["enterprise_value"] for row in model["sensitivity"]),
               "high":max(row["enterprise_value"] for row in model["sensitivity"]), "mid":v["enterprise_value"]}]
    for key, label in metrics.items():
        bands = {row["percentile"]:row["implied_ev"] for row in model["peer_valuation_ranges"] if row["metric"] == key}
        if bands:
            ranges.append(dict(method=label, low=bands["Q1"], high=bands["Q3"], mid=bands["Median"]))
    ranges.append(dict(method="Announced transaction EV", low=ev_line["disclosed_rounded_ev"],
                       high=ev_line["disclosed_rounded_ev"], mid=ev_line["disclosed_rounded_ev"]))
    chart = alt.Chart(pd.DataFrame(ranges)).encode(y=alt.Y("method:N", title=None, sort=None))
    bar = chart.mark_bar(color="#32638D", size=12).encode(x=alt.X("low:Q", title="USD millions"), x2="high:Q")
    center = chart.mark_tick(color="#112942", thickness=3, size=19).encode(x="mid:Q")
    st.altair_chart(bar+center, width="stretch")
    st.subheader("Enterprise value basis bridge")
    grid(model["valuation_bridge"])
    with st.expander("Through-cycle margin, capex and growth cases"):
        grid(model["through_cycle"])
    grid(model["forecast"])
elif page == "Comparables":
    stocks, deals = st.tabs(["Trading comparables", "Precedent transactions"])
    with stocks:
        st.info("December 15 closing prices use the latest filed share counts. Financial values stay in reporting currency.")
        grid(model["trading_comparables"], ("company", "ticker", "basis", "currency", "share_price", "market_cap",
                                          "enterprise_value", "ev_revenue", "ev_ebitda", "pe",
                                          "ev_ebitda_with_book_nci", "ev_basis"))
        grid(model["peer_valuation_ranges"])
    with deals:
        grid(model["precedent_analysis"])
elif page == "Merger consequences":
    cards([("First-year accretion", f"{model['deal_forecast'][0]['eps_accretion']:.1%}"),
           ("Illustrative goodwill · USDm", f"{bridge['goodwill']:,.0f}"),
           ("Maximum modeled price · USDm", f"{bridge['max_affordable_price']:,.0f}")])
    grid(model["deal_forecast"], ("year", "standalone_eps_jpy", "combined_eps_jpy", "eps_accretion",
                                  "incremental_earnings", "break_even_run_rate_synergy"))
    grid(model["deal_bridge"])
elif page == "Financing":
    grid(model["deal_bridge"], ("consideration", "fees", "uses", "new_debt", "buyer_cash"))
    grid(model["deal_forecast"], ("year", "opening_debt", "annual_repayment", "ending_debt",
                                  "new_debt_interest", "gross_leverage", "ebitda_interest_coverage"))
    st.subheader("USD funding exposure to JPY")
    grid(model["fx_sensitivity"])
elif page == "Synergies":
    st.metric("Five-year net synergy PV · USDm", f"{bridge['synergy_pv_5yr']:,.0f}")
    frame = pd.DataFrame(model["deal_forecast"])
    st.bar_chart(frame, x="year", y=["gross_synergy", "integration_cost"], stack=False)
    grid(model["deal_forecast"], ("year", "synergy_ramp", "gross_synergy", "integration_cost",
                                  "break_even_run_rate_synergy"))
    st.subheader("Recurring synergies required to bridge transaction value")
    st.caption("USD millions. This valuation hurdle is separate from the EPS-neutral run-rate threshold.")
    grid(model["synergy_break_even"])
elif page == "Regulatory risk":
    st.write("Scenarios isolate synergy timing. They leave contingent fee triggers and closing probabilities outside the model.")
    grid(model["regulatory_cases"])
elif page == "Downloads":
    for name in (
        "CROSSBORDER_MA_Advisory_Model.xlsx", "CROSSBORDER_Advisory_Pitchbook.pptx",
        "crossborder_research.sqlite",
    ):
        content, on_demand_workbook = downloadable(name)
        st.download_button(name, content, name)
        if on_demand_workbook:
            st.caption("Open in Excel to calculate the cloud-generated formula workbook.")
    memo = ROOT / "RESEARCH_MEMO.md"
    st.download_button(memo.name, memo.read_bytes(), memo.name)
