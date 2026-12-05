# CROSSBORDER
International M&A Transaction & Strategic Advisory

A reproducible synthetic-only case for a fictional cross-border steel merger. All issuer and transaction inputs and subsequent developments are invented. The demo uses no APIs and requires no credentials.

## Run locally
Use Python 3.12 from the repository root.

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m crossborder.build --mode research
python -m crossborder.workbook
python -m crossborder.pitchbook
python -m crossborder.release
python -m crossborder.verify
python -m crossborder.smoke
python -m streamlit run app.py
```

The command-line mode named research runs the full **synthetic** merger case. The separate demo mode is a compact synthetic DCF. Generated outputs are written to outputs/. The Excel model and 15-slide pitchbook are also available in artifacts/ and from the dashboard Downloads page. Open the workbook in Excel to recalculate after changing inputs. The Windows command `./verify-office.ps1` recalculates with desktop Office and renders the deck. Then run `python -m crossborder.verify --recalculated` to compare Excel values with Python.

## Methodology
See [the synthetic advisory memorandum](RESEARCH_MEMO.md). Model inputs and assumption registers are in [data/synthetic](data/synthetic). The dashboard includes historical-format statements, standalone forecasts, DCF, trading and transaction comparables, purchase accounting, EPS, financing, FX, synergies and regulatory sensitivities.

## Streamlit Community Cloud
Create a new app from this repository, use branch main and entry point app.py. In Advanced settings select Python 3.12. Leave Secrets empty. Deploy and open Downloads to verify the workbook, deck and database.
