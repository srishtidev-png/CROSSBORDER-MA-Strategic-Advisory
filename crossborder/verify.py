"""Inspect generated Office artifacts and reconcile actual Excel values when available."""

import argparse
import json
from math import isclose
from zipfile import ZipFile
from xml.etree import ElementTree as ET

from pptx import Presentation

from crossborder.model import ROOT, load_research, run_model
from crossborder.pitchbook import FILENAME as PPTX
from crossborder.workbook import FILENAME as XLSX, SHEETS

NS = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def expected_cells(model):
    v, deal = model["valuation"], model["deal_forecast"][0]
    bridge, target = model["deal_bridge"][0], model["target_statements"][0]
    audit = model["valuation_bridge"][0]
    tables = load_research()
    stats = 20 + len(tables["peer_ltm_points"]) + len(tables["peer_market_snapshot"])
    peer_checks = {
        f"{col}{index}": row[key]
        for index, row in enumerate(model["trading_comparables"], 6)
        for col, key in (("S","enterprise_value"), ("T","ev_revenue"), ("U","ev_ebitda"),
                         ("V","pe"), ("X","market_cap"), ("Z","ev_ebitda_with_book_nci"))
        if row[key] is not None
    }
    peer_checks.update({
        f"{col}{stats+index//3}": item[key]
        for index, item in enumerate(model["peer_valuation_ranges"])
        for col, key in (("DEF"[index%3],"multiple"), ("GHI"[index%3],"implied_ev"))
    })
    return {
        "Executive Summary": {"C7":model["premium"][0]["premium"], "C9":v["enterprise_value"],
                              "C10":v["equity_value"], "C11":v["wacc"], "C12":deal["eps_accretion"],
                              "C13":deal["gross_leverage"], "C14":deal["ebitda_interest_coverage"],
                              "C15":bridge["synergy_pv_5yr"], "C16":bridge["goodwill"],
                              "C17":deal["break_even_run_rate_synergy"], "C20":bridge["max_affordable_price"]},
        "Sources & Uses": {"C8":bridge["uses"], "C9":bridge["new_debt"]},
        "Balance Sheet": {"C6":target["closing_cash"], "G17":0},
        "Accretion & Dilution": {"C10":deal["standalone_eps_jpy"], "C11":deal["combined_eps_jpy"]},
        "FX Analysis": {"D6":model["fx_sensitivity"][0]["hedged_cash_cost_jpym"]},
        "Regulatory Scenarios": {"D7":model["regulatory_cases"][1]["modeled_synergy_pv"], "D8":0},
        "Sensitivity Analysis": {"C6":model["sensitivity"][0]["enterprise_value"],
                                 "E8":v["enterprise_value"],
                                 **{f"E{i}":row["enterprise_value"] for i,row in enumerate(model["through_cycle"],14)}},
        "Trading Comparables": peer_checks,
        "DCF Valuation": {"C29":audit["headline_implied_ev_adjustment"],"C31":audit["normalized_transaction_ev"],
                          "C33":audit["normalized_gap"],"C35":audit["gap_after_perpetual_synergies"]},
        "Synergies": {
            f"{col}{index}":row[key] for index,row in enumerate(model["synergy_break_even"],14)
            for col,key in (("D","five_year_synergy_pv"),("E","perpetual_synergy_pv"),
                            ("F","break_even_five_year_run_rate"),("G","break_even_perpetual_run_rate"))
        },
        "Validation Checks": {f"C{i}":0 for i in range(6, 13)},
    }


def validate(recalculated=False):
    out = ROOT / "outputs"
    references = expected_cells(run_model())
    count = 0
    comparisons = []
    with ZipFile(out / XLSX) as archive:
        assert not any(path.startswith("xl/externalLinks/") for path in archive.namelist())
        tree = ET.fromstring(archive.read("xl/workbook.xml"))
        names = [item.get("name") for item in tree.findall("s:sheets/s:sheet", NS)]
        assert tuple(names) == SHEETS
        for index, name in enumerate(names, 1):
            sheet = ET.fromstring(archive.read(f"xl/worksheets/sheet{index}.xml"))
            cells = {cell.get("r"): cell for cell in sheet.findall(".//s:c", NS)}
            count += sum(cell.find("s:f", NS) is not None for cell in cells.values())
            assert not any("#REF!" in (cell.findtext("s:f", default="", namespaces=NS))
                           for cell in cells.values()), name
            if recalculated:
                errors = [addr for addr, cell in cells.items() if cell.get("t") == "e"]
                assert not errors, f"{name} Excel errors: {errors}"
            for address, expected in references.get(name, {}).items():
                cell = cells[address]
                assert cell.find("s:f", NS) is not None, (name, address)
                if recalculated:
                    actual = float(cell.findtext("s:v", namespaces=NS))
                    assert isclose(actual, expected, rel_tol=1e-10, abs_tol=1e-7), (name, address, actual, expected)
                    comparisons.append(dict(sheet=name, cell=address, excel=actual,
                                            python=expected, difference=actual-expected))
    assert count >= 350
    pres = Presentation(out / PPTX)
    assert len(pres.slides) == 15
    for index, slide in enumerate(pres.slides, 1):
        assert len(slide.shapes) >= 7, index
        for shape in slide.shapes:
            assert shape.left + shape.width <= pres.slide_width+4, (index, shape.name)
            assert shape.top + shape.height <= pres.slide_height+4, (index, shape.name)
        if index > 1:
            assert slide.has_notes_slide
    if recalculated:
        (out / "excel_reconciliation.json").write_text(json.dumps(comparisons, indent=2), encoding="utf-8")
    print(f"Verified {len(names)} worksheets, {count} formula cells and 15 slide structures."
          f" Excel/Python tie-outs evaluated: {len(comparisons)}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recalculated", action="store_true", help="Check cached results after independent Excel recalc.")
    validate(parser.parse_args().recalculated)
