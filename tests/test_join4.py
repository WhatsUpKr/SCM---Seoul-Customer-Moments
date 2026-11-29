"""Join 4: the new-address signal and the reverse ETL payloads. Run: python -m unittest discover tests"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from agents.population import make_population  # noqa: E402
from agents.signals import MOVED, new_address_signal  # noqa: E402
from join4.sync_onesignal import MODEL_SQL, TAG_KEYS, payload_for, rows_local  # noqa: E402

HIDDEN = ("relationship_capital", "message_fatigue", "would_buy_anyway", "price_sensitivity",
          "life_moment", "annoyance", "buys_in_silent_week")


class Join4(unittest.TestCase):
    def test_signal_is_reproducible_and_changes_nobody(self):
        a, b = make_population(200, 42, 0.2), make_population(200, 42, 0.2)
        self.assertEqual(new_address_signal(a, 42), new_address_signal(b, 42))
        self.assertEqual(a, b)

    def test_signal_follows_moves_mostly(self):
        agents = make_population(5000, 3)
        seen = new_address_signal(agents, 3)
        movers = [x for x in agents if x.life_moment == MOVED]
        others = [x for x in agents if x.life_moment != MOVED]
        self.assertGreater(sum(seen[x.id] for x in movers) / len(movers), 0.5)
        self.assertLess(sum(seen[x.id] for x in others) / len(others), 0.05)

    def test_payload_carries_only_brand_tags(self):
        for row in rows_local():
            p = payload_for(row)
            self.assertEqual(set(p["properties"]["tags"]), set(TAG_KEYS))
            text = json.dumps(p)
            for h in HIDDEN:
                self.assertNotIn(h, text)

    def test_control_group_never_in_the_moving_audience(self):
        for row in rows_local():
            tags = payload_for(row)["properties"]["tags"]
            if tags["scm_control"] == "1":
                self.assertEqual(tags["scm_moving_audience"], "0")

    def test_model_reads_the_brand_dataset_only(self):
        self.assertIn("scm_brand.", MODEL_SQL)
        self.assertNotIn("scm_truth", MODEL_SQL)


if __name__ == "__main__":
    unittest.main()
