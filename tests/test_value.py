"""The value of a message against silence. Run: python -m unittest discover tests"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import join1.measure as M  # noqa: E402
import join1.value as V  # noqa: E402
from agents.population import make_population  # noqa: E402

MESSAGES = json.loads((ROOT / "join1" / "messages.json").read_text())


def week(agents, clickers=(), exits=()):
    out = []
    for a in agents:
        for m in MESSAGES:
            if a.holdout:
                out.append({"agent": a.id, "message": m["id"], "action": "not_sent", "holdout": True})
                continue
            act = "open_and_click" if (a.id, m["id"]) in clickers else "ignore"
            out.append({"agent": a.id, "message": m["id"], "action": act, "exited": (a.id, m["id"]) in exits})
    return out


class Value(unittest.TestCase):
    def test_power_formula(self):
        # 2 x (1.96 + 0.84)^2 x 0.5 x 0.5 / 0.05^2 = 1568
        self.assertEqual(V.n_per_arm(0.5, 0.05), 1568)
        self.assertGreater(V.n_per_arm(0.43, 0.0124), 20000)

    def test_silence_costs_nothing(self):
        agents = make_population(50, 1, 0.2)
        meta = {"seed": 1, "purchase_rule": "v2"}
        v = V.week_value(agents, week(agents), meta, MESSAGES)
        self.assertEqual((v["caused"], v["destroyed"], v["exits"]), (0, 0, 0))

    def test_unsubscribes_turn_the_verdict(self):
        agents = make_population(200, 4, 0.2)
        meta = {"seed": 4, "purchase_rule": "v2"}
        live = [a for a in agents if not a.holdout]
        clicks = {(a.id, "m1_promo") for a in live}
        calm = V.week_value(agents, week(agents, clicks), meta, MESSAGES)
        many_exits = {(a.id, "m5_third_push") for a in live}
        rough = V.week_value(agents, week(agents, clicks, many_exits), meta, MESSAGES)
        self.assertIn("nobody left", calm["verdict"])
        self.assertLess(rough["by_horizon"]["52"], calm["by_horizon"]["52"])

    def test_v2_gives_each_message_its_own_value(self):
        agents = make_population(300, 5, 0.0)
        meta = {"seed": 5, "purchase_rule": "v2"}
        clicks = {(a.id, m["id"]) for a in agents for m in MESSAGES[:2]}
        rows = {r["message"]: r for r in V.per_message(agents, week(agents, clicks), meta, MESSAGES)}
        self.assertGreater(rows["m2_reminder"]["true_marginal_purchases"], 0)
        self.assertEqual(rows["m4_content"]["true_marginal_purchases"], 0)

    def test_v1_unchanged_for_past_runs(self):
        agents = make_population(120, 42, 0.2)
        r = week(agents, {(a.id, "m1_promo") for a in agents[::3]})
        self.assertEqual(M.measure(agents, r, 42), M.measure(agents, r, 42, "v1"))

    def test_sensitivity_restores_parameters(self):
        agents = make_population(40, 2, 0.2)
        before = (M.CLICK_LIFT, M.EXIT_KEEP, dict(V.COST_KRW))
        V.sensitivity(agents, week(agents), {"seed": 2, "purchase_rule": "v2"}, MESSAGES)
        self.assertEqual(before, (M.CLICK_LIFT, M.EXIT_KEEP, V.COST_KRW))


if __name__ == "__main__":
    unittest.main()


class Expected(unittest.TestCase):
    def test_expected_truth_matches_many_draws(self):
        agents = make_population(150, 9, 0.2)
        live = [a for a in agents if not a.holdout]
        r = week(agents, {(a.id, m["id"]) for a in live[::2] for m in MESSAGES[:2]}, {(a.id, "m5_third_push") for a in live[::7]})
        c, d = V.expected_truth(agents, r, "v2")
        draws = [V.truth_net(agents, r, s, "v2") for s in range(400)]
        self.assertAlmostEqual(sum(x[0] for x in draws) / 400, c, delta=0.6)
        self.assertAlmostEqual(sum(x[1] for x in draws) / 400, d, delta=0.4)


class Scale(unittest.TestCase):
    def test_bigger_bases_see_more(self):
        import join1.scale as S
        agents = make_population(300, 11, 0.2)
        live = [a for a in agents if not a.holdout]
        r = week(agents, {(a.id, "m1_promo") for a in live})
        rows = S.run(S.profiles(agents, r), sizes=(500, 50_000), seed=1, budget=2_000_000)
        self.assertGreater(rows[1]["right_sign_confident"], rows[0]["right_sign_confident"])
        self.assertLess(rows[1]["estimate_p95"] - rows[1]["estimate_p5"], rows[0]["estimate_p95"] - rows[0]["estimate_p5"])
