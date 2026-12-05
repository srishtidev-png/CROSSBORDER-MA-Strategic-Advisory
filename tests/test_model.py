import unittest

from crossborder.model import dcf, load_research, run_model


class ModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = run_model()

    def test_synthetic_provenance(self):
        self.assertEqual({row["id"] for row in load_research()["sources"]}, {"SYN", "SYN_REVIEW"})

    def test_balance_sheet_ties(self):
        for year in self.model["target_statements"]:
            self.assertAlmostEqual(year["balance_check"], 0)

    def test_sources_equal_uses(self):
        result = self.model["deal_bridge"][0]
        self.assertAlmostEqual(result["new_debt"] + result["buyer_cash"], result["uses"])

    def test_dcf_components(self):
        v = self.model["valuation"]
        self.assertAlmostEqual(v["explicit_pv"] + v["terminal_pv"], v["enterprise_value"])

    def test_invalid_terminal_growth(self):
        with self.assertRaises(ValueError):
            dcf(self.model["forecast"], .05, .05)

    def test_peer_multiples_and_precedent_exclusions(self):
        for peer in self.model["trading_comparables"]:
            self.assertAlmostEqual(peer["enterprise_value"] / float(peer["ltm_ebitda"]), peer["ev_ebitda"])
        self.assertEqual(sum(row["include_ltm_control"] == "yes" for row in self.model["precedent_analysis"]), 4)

    def test_gap_uses_normalized_transaction_ev(self):
        row = self.model["valuation_bridge"][0]
        self.assertAlmostEqual(row["normalized_transaction_ev"] - self.model["valuation"]["enterprise_value"],
                               row["normalized_gap"])

    def test_small_demo(self):
        self.assertEqual(run_model("demo")["history"]["revenue"], 3600)
