"""
Tests for the calculations. Run without Django:   python -m unittest reports.tests -v
(Later also works with:  python manage.py test reports)
"""
import unittest

from .calculations import (batch_balance, campaign_balance, format_percent, percent,
                           species_results)


class PercentTests(unittest.TestCase):
    def test_normal(self):
        self.assertAlmostEqual(percent(850, 1000), 85.0)

    def test_zero_denominator_gives_none(self):
        self.assertIsNone(percent(5, 0))
        self.assertEqual(format_percent(None), "-")

    def test_format(self):
        self.assertEqual(format_percent(70.8333), "70.8 %")


class SpeciesResultsTests(unittest.TestCase):
    ROWS = [
        {"species": "Cattle", "target": 1200, "presented": 1100, "vaccinated": 850},
        {"species": "Sheep", "target": 3400, "presented": 3100, "vaccinated": 2900},
    ]

    def test_not_vaccinated_and_total(self):
        rows = species_results(self.ROWS)
        self.assertEqual(rows[0]["not_vaccinated"], 250)
        total = rows[-1]
        self.assertEqual(total["species"], "TOTAL")
        self.assertEqual((total["target"], total["presented"], total["vaccinated"]), (4600, 4200, 3750))
        self.assertEqual(total["not_vaccinated"], 450)

    def test_coverage_basis(self):
        by_target = species_results(self.ROWS, basis="target")
        by_presented = species_results(self.ROWS, basis="presented")
        self.assertEqual(by_target[0]["coverage"], "70.8 %")      # 850 / 1200
        self.assertEqual(by_presented[0]["coverage"], "77.3 %")   # 850 / 1100

    def test_vaccinated_more_than_presented_is_an_error(self):
        bad = [{"species": "Cattle", "target": 10, "presented": 5, "vaccinated": 6}]
        with self.assertRaises(ValueError):
            species_results(bad)


class BalanceTests(unittest.TestCase):
    BATCH = {"vaccine": "V", "batch_no": "L1", "expiry": "", "vials_received": 100,
             "doses_per_vial": 10, "doses_used": 850, "sealed_returned": 8,
             "empty_returned": 85, "broken_lost": 2, "counted_remaining": 130}

    def test_expected_remaining(self):
        b = batch_balance(self.BATCH)
        self.assertEqual(b["total_received"], 1000)
        self.assertEqual(b["expected_remaining"], 130)      # 1000 - 850 - 2*10
        self.assertEqual(b["discrepancy"], 0)

    def test_empty_and_sealed_vials_are_not_subtracted(self):
        a = batch_balance(self.BATCH)
        b = batch_balance({**self.BATCH, "empty_returned": 0, "sealed_returned": 0})
        self.assertEqual(a["expected_remaining"], b["expected_remaining"])

    def test_discrepancy_sign(self):
        b = batch_balance({**self.BATCH, "counted_remaining": 129})
        self.assertEqual(b["discrepancy"], -1)

    def test_no_count_yet(self):
        b = batch_balance({**self.BATCH, "counted_remaining": None})
        self.assertIsNone(b["discrepancy"])

    def test_campaign_totals(self):
        other = {**self.BATCH, "batch_no": "L2", "counted_remaining": 129}
        total = campaign_balance([self.BATCH, other])
        self.assertEqual(total["expected_remaining"], 260)
        self.assertEqual(total["counted_remaining"], 259)
        self.assertEqual(total["discrepancy"], -1)


if __name__ == "__main__":
    unittest.main()
