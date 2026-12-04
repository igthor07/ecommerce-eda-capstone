"""Small deterministic checks; run from repository root with unittest."""
import unittest
import pandas as pd
from scripts.data_cleaning import parse_dates, deduplicate_and_fill, load_data
from tempfile import TemporaryDirectory
from pathlib import Path

class CleaningTests(unittest.TestCase):
    def test_iso_first(self):
        dates = parse_dates(pd.Series(["2024-03-04", "13/04/2024", "bad"]), True)
        self.assertEqual(dates.iloc[0], pd.Timestamp("2024-03-04"))
        self.assertEqual(dates.iloc[1], pd.Timestamp("2024-04-13"))
        self.assertTrue(pd.isna(dates.iloc[2]))

    def test_duplicate_and_median(self):
        df = pd.DataFrame({"product_category": ["Books", "Books", "Books"],
            "delivery_date": [None, None, None], "seller_rating": [4., None, 4.],
            "customer_rating": [3., None, 3.], "payment_mode": ["UPI", None, "UPI"]})
        log = []
        clean = deduplicate_and_fill(df, log)
        self.assertEqual(len(clean), 2)
        self.assertEqual(clean.seller_rating.tolist(), [4., 4.])
        self.assertEqual(clean.payment_mode.tolist(), ["UPI", "Unknown"])

    def test_missing_columns(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "invalid.csv"
            path.write_text("x\n1\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Missing columns"):
                load_data(path)

if __name__ == "__main__":
    unittest.main()
