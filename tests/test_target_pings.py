"""Regression tests for the streaming loader. Run from the repo root with PYTHONPATH=src."""
from pathlib import Path
import tempfile
import unittest

import pandas as pd
from trajectory_engine import load_target_pings, normalize_route_base


class TargetPings(unittest.TestCase):
    def check(self, col, routes):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "pings.parquet"
            df = pd.DataFrame({col: routes, "seq": range(len(routes))})
            df.to_parquet(path, index=False)
            expected = pd.read_parquet(path)
            targets = {"B41", "BX6", "41"}
            expected["_route_norm"] = normalize_route_base(expected[col])
            expected = expected[expected["_route_norm"].isin(targets)]
            actual = load_target_pings(path, targets)
            if expected.empty:
                self.assertTrue(actual.empty)
            else:
                pd.testing.assert_frame_equal(expected.reset_index(drop=True), actual.reset_index(drop=True))

    def test_agency_prefix_and_null(self):
        for col in ("route", "route_id", "route_id_base"):
            with self.subTest(col=col):
                self.check(col, ["x", None, " b41 ", "MTA NYCT_BX6+", "MTA_B41", "MTABC_B41", "x"])

    def test_non_string_fallback(self):
        self.check("route_id", [41, 42, 41])

    def test_empty_match(self):
        self.check("route_id", ["B40", None, "B43"])

    def test_preserve_order_across_batches(self):
        self.check("route_id_base", ["B41"] + ["B40"] * 131072 + ["BX6+", "B41"])


if __name__ == "__main__":
    unittest.main()
