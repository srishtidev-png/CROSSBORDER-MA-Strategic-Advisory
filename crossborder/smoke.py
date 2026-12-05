"""Run the Streamlit UI through AppTest across all research and demo states."""

from streamlit.testing.v1 import AppTest

from crossborder.model import ROOT


def smoke():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=90).run()
    modes = app.sidebar.radio[0].options
    pages = app.sidebar.radio[1].options
    count = 0
    for mode in modes:
        app.sidebar.radio[0].set_value(mode).run()
        for page in pages:
            app.sidebar.radio[1].set_value(page).run()
            assert not app.exception, f"{mode} | {page}: {list(app.exception)}"
            assert app.title[0].value == page
            if mode == "Synthetic offline demo":
                assert app.warning and "Synthetic offline demo" in app.warning[0].value
            if mode == "Synthetic merger case" and page == "Valuation":
                before = app.metric[-1].value
                app.slider[0].set_value(12.0).run()
                assert not app.exception
                assert app.metric[-1].value != before
            count += 1
    print(f"{count} dashboard page and mode combinations exercised.")


if __name__ == "__main__":
    smoke()
