"""Build the 15-slide independent advisory pitchbook from research outputs."""

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

from crossborder.model import ROOT, load_research, run_model

FILENAME = "CROSSBORDER_Advisory_Pitchbook.pptx"
NAVY = "112942"
SLATE = "52677D"
BLUE = "32638D"
PALE = "EDF2F7"
WHITE = "FFFFFF"


def rgb(hex_color):
    return RGBColor.from_string(hex_color)


def text_box(slide, text, x, y, width, height, size, color=NAVY, bold=False, align=None):
    frame = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(width), Inches(height)).text_frame
    frame.word_wrap = True
    frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
    frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    paragraph = frame.paragraphs[0]
    paragraph.text = text
    paragraph.font.name = "Arial"
    paragraph.font.size = Pt(size)
    paragraph.font.bold = bold
    paragraph.font.color.rgb = rgb(color)
    if align:
        paragraph.alignment = align


def box(slide, x, y, w, h, fill):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = rgb(fill)
    shape.line.fill.background()


def table(slide, headers, rows, widths=None):
    n = len(headers)
    widths = widths or [11.9/n]*n
    y = 2.0
    for index, record in enumerate([headers, *rows]):
        x = .72
        fill = NAVY if index == 0 else (PALE if index % 2 else WHITE)
        size = 13 if index == 0 else 15
        for col, (value, width) in enumerate(zip(record, widths, strict=True)):
            box(slide, x, y, width, .48, fill)
            align = PP_ALIGN.RIGHT if col and n >= 3 else PP_ALIGN.LEFT
            text_box(slide, str(value), x+.10, y+.02, width-.20, .44, size,
                     WHITE if index == 0 else NAVY, index == 0, align)
            x += width
        y += .49


def note(slide, content, y=5.8):
    text_box(slide, content, .73, y, 11.76, .68, 16, SLATE)


def bars(slide, values, maximum, unit):
    for index, (name, amount) in enumerate(values):
        y = 2.05+.65*index
        text_box(slide, name, .73, y, 3.4, .36, 15)
        box(slide, 4.15, y+.04, max(.03, 6.3*amount/maximum), .27, BLUE)
        text_box(slide, f"{amount:,.1f} {unit}", 10.6, y, 1.9, .36, 15, NAVY, True)


def build_pitchbook(destination=None):
    destination = destination or ROOT / "outputs" / FILENAME
    pres = Presentation()
    pres.core_properties.author = "CROSSBORDER Synthetic Demo"
    pres.core_properties.last_modified_by = "CROSSBORDER Synthetic Demo"
    pres.slide_width, pres.slide_height = Inches(13.333), Inches(7.5)
    layout = pres.slide_layouts[6]
    m = run_model()
    v, t = m["valuation"], m["premium"][0]
    b, f = m["deal_bridge"][0], m["deal_forecast"][0]
    bridge = m["valuation_bridge"][0]
    cover = pres.slides.add_slide(layout)
    box(cover, 0, 0, 13.333, 7.5, NAVY)
    box(cover, 0, 0, 13.333, .13, BLUE)
    box(cover, .78, 4.8, 11.7, .026, "8196AB")
    text_box(cover, "CROSSBORDER", .78, 1.28, 11.8, 1, 54, WHITE, True)
    text_box(cover, "International M&A Transaction & Strategic Advisory", .82, 2.51, 11.6, .52, 23, WHITE)
    text_box(cover, "Fictional cross-border steel merger", .82, 3.18, 11.6, .65, 27, "C8D7E6")
    text_box(cover, "Synthetic-only demonstration", .82, 5.03, 11.8, .45, 15, "C8D7E6")
    text_box(cover, "Illustrative information cutoff | 18 December 2023", .82, 5.58, 11.8, .43, 15, "C8D7E6")

    def slide(title, explanation, metrics):
        s = pres.slides.add_slide(layout)
        box(s, 0, 0, 13.333, .13, NAVY)
        text_box(s, title, .72, .42, 11.9, .69, 30, NAVY, True)
        text_box(s, "FICTIONAL CASE | Synthetic financial information", .74, 1.19, 11.82, .55, 17, SLATE)
        table(s, ["Measure", "Model result"], metrics, [7.4, 4.5])
        note(s, explanation)
        box(s, .73, 6.84, 11.85, .015, "CBD5E0")
        text_box(s, "CROSSBORDER | Offline demo", .73, 6.95, 11, .23, 9, SLATE)
        text_box(s, str(len(pres.slides)).zfill(2), 11.95, 6.94, .59, .26, 10, SLATE)
        s.notes_slide.notes_text_frame.text = explanation + " Source: generated inputs in data/synthetic."

    def money(value):
        return f"{value:,.0f}"

    slide("Transaction summary", "The fictional buyer offers USD cash for the fictional target.",
          [("Offer per share (USD)", f"{t['offer']:.2f}"), ("Premium", f"{t['premium']:.1%}"),
           ("Normalized transaction EV (USDm)", money(bridge["normalized_transaction_ev"]))])
    slide("Information chronology", "The fictional subsequent event is isolated from announcement valuation.",
          [(row["event"], row["date"]) for row in load_research()["timeline"]])
    slide("Buyer standalone", "A March fiscal year and JPY reporting basis are retained for the fictional buyer.",
          [(f"Fiscal year ending {row['fiscal_end']} revenue (JPYm)", money(row["revenue"])) for row in m["buyer_forecast"]])
    slide("Target standalone", "The opening September LTM uses full-year results plus current YTD less prior YTD.",
          [(key.upper() + " (USDm)", money(m["history"][key])) for key in ("revenue", "ebit", "ebitda")])
    slide("Standalone DCF and discount rate", "The DCF uses unlevered USD cash flows and a perpetual terminal value.",
          [("WACC", f"{v['wacc']:.2%}"), ("Terminal growth", f"{v['growth']:.2%}"),
           ("Enterprise value (USDm)", money(v["enterprise_value"]))])
    slide("Trading comparables", "Peer EV uses market equity plus debt less cash and liquid investments.",
          [(row["company"], f"{row['ev_ebitda']:.1f}x EV / EBITDA") for row in m["trading_comparables"]])
    slide("Precedent transactions", "Four fictional control deals have an observable LTM multiple. Two lack EBITDA.",
          [(row["target"], f"{row['observable_multiple']:.1f}x" if row["observable_multiple"] else "Excluded") for row in m["precedent_analysis"]])
    slide("Valuation range", "Scenario endpoints reflect the WACC and perpetual growth grid.",
          [("DCF low (USDm)", money(min(row["enterprise_value"] for row in m["sensitivity"]))),
           ("DCF base (USDm)", money(v["enterprise_value"])),
           ("DCF high (USDm)", money(max(row["enterprise_value"] for row in m["sensitivity"])))])
    slide("Sources and uses", "Gross funding uses include cash consideration and fees.",
          [(label, money(b[key])) for label, key in (("Uses (USDm)", "uses"), ("New debt (USDm)", "new_debt"), ("Buyer cash (USDm)", "buyer_cash"))])
    slide("Purchase accounting", "The illustrative step-ups drive deferred taxes and incremental depreciation and amortization.",
          [("Consideration (USDm)", money(b["consideration"])), ("Illustrative goodwill (USDm)", money(b["goodwill"]))])
    slide("Accretion and financing", "Debt amortization and year-one earnings feed the pro forma ratios.",
          [("Year-one EPS change", f"{f['eps_accretion']:.1%}"), ("Gross leverage", f"{f['gross_leverage']:.1f}x"),
           ("EBITDA interest coverage", f"{f['ebitda_interest_coverage']:.1f}x")])
    slide("Synergies and integration", "The five-year net PV includes modeled integration costs and excludes a terminal value.",
          [("Five-year net synergy PV (USDm)", money(b["synergy_pv_5yr"])), ("Normalized valuation gap (USDm)", money(bridge["normalized_gap"]))])
    slide("FX and regulatory risk", "The separate FX schedule treats JPY funding exposure. This table shows synergy timing risk.",
          [(row["case"].replace("_", " ").title(), money(row["modeled_synergy_pv"]) + " USDm") for row in m["regulatory_cases"]])
    slide("Advisory assessment", "The fictional valuation gap is a synergy hurdle. Margin, capex and terminal assumptions can change the result.",
          [("Standalone enterprise value (USDm)", money(v["enterprise_value"])), ("Normalized transaction EV (USDm)", money(bridge["normalized_transaction_ev"])),
           ("Gap after perpetual synergies (USDm)", money(bridge["gap_after_perpetual_synergies"]))])
    destination.parent.mkdir(parents=True, exist_ok=True)
    pres.save(destination)
    return destination


if __name__ == "__main__":
    print(build_pitchbook())
