"""The KOSIS calibration of the population. Run: python -m unittest discover tests"""
import json
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from agents.population import KOSIS_FILE, kosis_cells, make_population, population_from_meta  # noqa: E402


class Population(unittest.TestCase):
    def test_census_file_is_consistent(self):
        doc = json.loads(KOSIS_FILE.read_text())
        self.assertEqual(doc["source"]["tblId"], "DT_1JC1517")
        for d in doc["districts"].values():
            self.assertEqual(len(d["rows"]), len(doc["householder_age"]))
            for row in d["rows"]:
                self.assertLessEqual(sum(v or 0 for v in row[1:]), row[0])

    def test_cells_add_up_to_the_census(self):
        doc = json.loads(KOSIS_FILE.read_text())
        total = sum(row[0] for d in doc["districts"].values() for row in d["rows"])
        self.assertEqual(sum(kosis_cells()[1]), total)

    def test_large_draw_matches_the_census_shares(self):
        cells, weights = kosis_cells()
        total = sum(weights)
        agents = make_population(20000, 7)
        for field, pos in (("district", 0), ("age_band", 1), ("household", 2)):
            want = Counter()
            for k, w in zip(cells, weights):
                want[k[pos]] += w / total
            got = Counter(getattr(a, field) for a in agents)
            for value, share in want.items():
                self.assertAlmostEqual(got[value] / len(agents), share, delta=0.015, msg=f"{field}={value}")

    def test_past_runs_rebuild_with_their_own_population(self):
        meta = json.loads((ROOT / "results" / "join1_live_meta.json").read_text())
        data = json.loads((ROOT / "docs" / "data.json").read_text())
        rebuilt = {a.id: a for a in population_from_meta(meta)}
        for row in data["agents"]:
            a = rebuilt[row["id"]]
            self.assertEqual((a.district, a.age_band, a.household), (row["district"], row["age_band"], row["household"]))

    def test_meta_without_version_means_uniform(self):
        self.assertEqual(population_from_meta({"agents": 20, "seed": 42, "holdout": 0.2}),
                         make_population(20, 42, 0.2, "uniform"))


if __name__ == "__main__":
    unittest.main()
