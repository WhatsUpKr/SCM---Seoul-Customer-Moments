"""Season 2: the five message tests. Run: python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from agents.population import make_population  # noqa: E402
import season2.run as S  # noqa: E402
import season2.analyse as A  # noqa: E402


class Season2(unittest.TestCase):
    def test_persona_no_longer_states_the_plan(self):
        for a in make_population(40, 3):
            text = S.persona(a)
            self.assertNotIn("planning to shop", text)
            self.assertNotIn("no plan", text)
            self.assertIn("fridge", text)

    def test_weeks_are_reproducible_and_well_formed(self):
        agents = make_population(200, 5, 0.15)
        w1, w2 = S.assign_weeks(agents, 5), S.assign_weeks(agents, 5)
        self.assertEqual(w1, w2)
        for wk in w1.values():
            self.assertEqual(len(wk["plan"]), wk["k"])
            self.assertTrue(wk["plan"][0].startswith("offer_"))
            self.assertTrue(all(m in S.BY_ID for m in wk["plan"]))

    def test_every_offer_carries_the_ad_label(self):
        for m in S.MESSAGES:
            if m["slot"] in ("offer", "nudge"):
                self.assertTrue(m["text"].startswith("(광고)"), m["id"])

    def test_silence_is_worth_zero(self):
        a = make_population(30, 1)[0]
        msgs = {m["id"]: m for m in S.MESSAGES}
        rs = [{"agent": a.id, "message": "nudge_1", "action": "not_sent"}]
        self.assertEqual(A.week_value(a, rs, msgs, 1000.0), 0.0)

    def test_a_coupon_costs_margin_on_sure_things(self):
        planner = next(a for a in make_population(200, 2) if a.would_buy_anyway)
        msgs = {m["id"]: m for m in S.MESSAGES}
        click = lambda mid: [{"agent": planner.id, "message": mid, "action": "open_and_click"}]
        coupon = A.week_value(planner, click("offer_discount_formal_kakao"), msgs, 0.0)
        recipe = A.week_value(planner, click("offer_content_formal_kakao"), msgs, 0.0)
        self.assertAlmostEqual(recipe - coupon, A.DISCOUNT * A.BASKET_KRW, places=6)


if __name__ == "__main__":
    unittest.main()
