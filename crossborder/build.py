"""Build the portable research database without making network requests."""

import argparse
import json
import sqlite3

from crossborder.model import ROOT, load_research, run_model


def write_rows(db, name, rows):
    columns = list(rows[0])
    def sql_type(value):
        return "INTEGER" if isinstance(value, int) else "REAL" if isinstance(value, float) else "TEXT"

    schema = ", ".join(f'"{key}" {sql_type(rows[0][key])}' for key in columns)
    db.execute(f'DROP TABLE IF EXISTS "{name}"')
    db.execute(f'CREATE TABLE "{name}" ({schema})')
    bindings = ", ".join("?" for _ in columns)
    db.executemany(f'INSERT INTO "{name}" VALUES ({bindings})', [tuple(row[key] for key in columns) for row in rows])


def build(mode):
    model = run_model(mode)
    path = ROOT / "outputs" / f"crossborder_{mode}.sqlite"
    path.parent.mkdir(exist_ok=True)
    with sqlite3.connect(path) as db:
        db.execute("BEGIN")
        if mode == "research":
            for name, rows in load_research().items():
                write_rows(db, name, rows)
            db.execute("CREATE VIEW IF NOT EXISTS announcement_terms AS SELECT * FROM terms WHERE phase='announcement'")
            db.execute("CREATE VIEW IF NOT EXISTS post_announcement_review AS SELECT * FROM terms WHERE phase='review'")
            for name in ("deal_bridge", "deal_forecast", "fx_sensitivity", "regulatory_cases",
                         "target_statements", "buyer_forecast", "trading_comparables", "precedent_analysis",
                         "premium", "valuation_bridge", "synergy_break_even", "through_cycle",
                         "peer_valuation_ranges"):
                if model[name]:
                    write_rows(db, name, model[name])
                else:
                    db.execute(f'DROP TABLE IF EXISTS "{name}"')
        for name in ("forecast", "sensitivity"):
            write_rows(db, name, model[name])
        write_rows(db, "valuation", [model["valuation"]])
        write_rows(db, "opening_ltm", [model["history"]])
        write_rows(db, "metadata", [{"mode": mode}])
    path.with_suffix(".json").write_text(json.dumps(model, indent=2), encoding="utf-8")
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("research", "demo"), default="research")
    print(build(parser.parse_args().mode))
