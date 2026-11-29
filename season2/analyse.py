"""Season 2: turn the week into value against silence, test by test.

For each household, the value of its week against the same week in silence:

  value = (P(shop | week) - P(shop | silence)) x margin
          - sending cost
          - unsubscribed x value of a reachable customer
          - coupon redeemed on a purchase x 10% of the basket

Purchases are averaged over the purchase dice (exact, rule v2 of
join1/measure.py). Arms were drawn at random between households, so each
test compares groups of different households: the ranges below are bootstrap
ranges over households, and they are the honest uncertainty of the world.

Test 1 (who not to message) uses the last message of each week, withheld from
a random half. For a household that got it, removing it is an exact
counterfactual: nothing came after it.

Usage:
  python season2/analyse.py            # latest live run, else the dry run
"""

import json
import random
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import join1.measure as M  # noqa: E402
from join1.value import BASKET_KRW, GROSS_MARGIN, COST_KRW  # noqa: E402
from agents.population import population_from_meta  # noqa: E402

DISCOUNT = 0.10
REACH_WEEKS = 26          # a lost contact = 26 weeks of what the messages add per customer (assumption)
MARGIN = BASKET_KRW * GROSS_MARGIN
COST = {**COST_KRW, "lms": 39.0}   # LMS 39 KRW: Hackle price list, Jan 2026 (VAT excl.)


def load(tag=None):
    out = ROOT / "results"
    tag = tag or ("live" if (out / "s2_live_reactions.json").exists() else "dry")
    meta = json.loads((out / f"s2_{tag}_meta.json").read_text())
    weeks = json.loads((out / f"s2_{tag}_weeks.json").read_text())
    reactions = json.loads((out / f"s2_{tag}_reactions.json").read_text())
    messages = {m["id"]: m for m in json.loads((ROOT / "season2" / "messages.json").read_text())}
    return tag, population_from_meta(meta), weeks, reactions, messages, meta


def expected(agent, rs):
    """(P(shop | this week), P(shop | silence)), exact over the purchase dice."""
    if agent.would_buy_anyway:
        return (M.EXIT_KEEP if any(r.get("exited") for r in rs) else 1.0), 1.0
    lift = M.CLICK_LIFT * (0.5 + agent.relationship_capital)
    clicks = sum(r["action"] == "open_and_click" for r in rs)
    return M.BASE_BUY + (1 - M.BASE_BUY) * (1 - (1 - lift) ** clicks), M.BASE_BUY


def week_value(agent, rs, messages, reach):
    sent = [r for r in rs if r["action"] != "not_sent"]
    p_week, p_silence = expected(agent, sent)
    cost = sum(COST[messages[r["message"]]["channel"]] for r in sent)
    exited = any(r.get("exited") for r in sent)
    coupon = any(r["action"] == "open_and_click" and messages[r["message"]].get("kind") == "discount" for r in sent)
    return ((p_week - p_silence) * MARGIN - cost - (reach if exited else 0.0)
            - (p_week * DISCOUNT * BASKET_KRW if coupon else 0.0))


def rows(agents, weeks, reactions, messages, reach):
    by = {}
    for r in reactions:
        by.setdefault(r["agent"], []).append(r)
    out = []
    for a in agents:
        if a.holdout:
            continue
        rs, wk = by.get(a.id, []), weeks[a.id]
        sent = [r for r in rs if r["action"] != "not_sent"]
        last = rs[-1] if rs else None
        row = {"agent": a, "week": wk, "value": week_value(a, rs, messages, reach),
               "clicked": any(r["action"] == "open_and_click" for r in sent),
               "exited": any(r.get("exited") for r in sent),
               "chose_less": any(r["action"] == "choose_less" for r in sent), "sent": len(sent)}
        # Test 1: the last planned message, when the household was still reachable for it.
        prior = rs[:-1]
        reachable = last is not None and not any(r.get("exited") or r["action"] == "choose_less" for r in prior)
        if reachable:
            row["last_received"] = last["action"] != "not_sent"
            row["segment"] = ("clicked before" if any(r["action"] == "open_and_click" for r in prior) else
                              "opened before" if any(r["action"] == "open_only" for r in prior) else "ignored before")
            if row["last_received"]:
                row["last_uplift"] = row["value"] - week_value(a, prior, messages, reach)
        out.append(row)
    return out


def boot(values, n=2000, seed=3):
    v = np.array(values, dtype=float)
    if len(v) < 2:
        return None, None
    idx = np.random.default_rng(seed).integers(0, len(v), (n, len(v)))
    means = v[idx].mean(axis=1)
    return round(float(np.percentile(means, 2.5))), round(float(np.percentile(means, 97.5)))


def compare(R, key, labels):
    out = []
    for lab in labels:
        g = [r for r in R if key(r) == lab]
        if not g:
            continue
        lo, hi = boot([r["value"] for r in g])
        out.append({"arm": str(lab), "households": len(g), "value_per_household": round(float(np.mean([r["value"] for r in g]))),
                    "ci95": [lo, hi], "click_rate": round(float(np.mean([r["clicked"] for r in g])), 3),
                    "unsub_rate": round(float(np.mean([r["exited"] for r in g])), 3),
                    "messages_sent": round(float(np.mean([r["sent"] for r in g])), 2)})
    return out


def realized_purchases(agents, weeks, reactions, seed):
    """One draw of the dice per household, as a brand would observe it."""
    dice, mdice = random.Random(seed + 2), random.Random(seed + 17)
    by = {}
    for r in reactions:
        by.setdefault(r["agent"], []).append(r)
    out = {}
    for a in agents:
        u = dice.random()
        md = [mdice.random() for _ in range(M.MESSAGE_SLOTS)]
        sent = [r for r in by.get(a.id, []) if r["action"] != "not_sent"]
        if a.would_buy_anyway:
            out[a.id] = (u < M.EXIT_KEEP) if any(r.get("exited") for r in sent) else True
        else:
            lift = M.CLICK_LIFT * (0.5 + a.relationship_capital)
            out[a.id] = u < M.BASE_BUY or any(r["action"] == "open_and_click" and md[i] < lift for i, r in enumerate(sent))
    return out


def policies(R, bought, reach):
    """Test 1: who should get the last message of the week?"""
    elig = [r for r in R if "last_received" in r]
    got = [r for r in elig if r["last_received"]]
    if not got:
        return None
    segs = ["clicked before", "opened before", "ignored before"]
    brand = {}
    for s in segs:
        g = [r for r in elig if r["segment"] == s and r["last_received"]]
        h = [r for r in elig if r["segment"] == s and not r["last_received"]]
        if len(g) < 5 or len(h) < 5:
            brand[s] = None
            continue
        lift = np.mean([bought[r["agent"].id] for r in g]) - np.mean([bought[r["agent"].id] for r in h])
        unsub_last = np.mean([r["exited"] for r in g])   # reachable before, so any exit happened on the last message
        brand[s] = round(float(lift * MARGIN - 0.55 - unsub_last * reach), 1)   # last message is a push
    per = lambda sel: round(float(sum(r["last_uplift"] for r in got if sel(r)) / len(got) * 1000))
    true_by_seg = {s: round(float(np.mean([r["last_uplift"] for r in got if r["segment"] == s])), 1)
                   for s in segs if any(r["segment"] == s for r in got)}
    return {
        "eligible": len(elig), "received": len(got),
        "true_uplift_by_segment": true_by_seg,
        "brand_estimate_by_segment": brand,
        "value_per_1000_eligible": {
            "send to everyone": per(lambda r: True),
            "send to past clickers": per(lambda r: r["segment"] == "clicked before"),
            "send where the brand's test says it pays": per(lambda r: (brand.get(r["segment"]) or -1) > 0),
            "send to no one": 0,
            "perfect targeting (truth, not available to a brand)": per(lambda r: r["last_uplift"] > 0),
        },
    }


def marginal_by_count(R):
    """Test 4: value of the last message, by how many messages the week planned."""
    out = []
    for k in (2, 3, 4, 5):
        g = [r["last_uplift"] for r in R if r["week"]["k"] == k and r.get("last_received")]
        if g:
            lo, hi = boot(g)
            out.append({"messages_in_week": k, "households": len(g), "last_message_value": round(float(np.mean(g)), 1), "ci95": [lo, hi]})
    return out


def main():
    tag, agents, weeks, reactions, messages, meta = load()
    # A lost contact is worth what messages add to a reachable customer. If this run's week
    # loses money on average, its own figure would price a contact at zero, so the Season 1
    # week (plain promo and content, no coupon test) is the reference when it exists.
    s1 = ROOT / "results" / f"value_{tag}_report.json"
    if s1.exists():
        weekly_gain = max(json.loads(s1.read_text())["week"]["weekly_net_per_customer"], 0.0)
    else:
        R0 = rows(agents, weeks, reactions, messages, 0.0)
        weekly_gain = max(float(np.mean([r["value"] for r in R0])), 0.0)
    reach = weekly_gain * REACH_WEEKS
    R = rows(agents, weeks, reactions, messages, reach)
    bought = realized_purchases(agents, weeks, reactions, meta["seed"])
    report = {
        "run": tag, "households": len(R), "reach_value": round(reach), "weekly_gain_per_household": round(weekly_gain, 1),
        "parameters": {"basket": BASKET_KRW, "gross_margin": GROSS_MARGIN, "discount": DISCOUNT, "cost": COST, "reach_weeks": REACH_WEEKS},
        "tests": {
            "discount": compare(R, lambda r: r["week"]["offer_kind"], ["discount", "content"]),
            "tone": compare(R, lambda r: r["week"]["tone"], ["formal", "friendly"]),
            "channel": compare(R, lambda r: r["week"]["channel"], ["kakao", "lms"]),
            "preference": compare(R, lambda r: "offered" if r["week"]["pref"] else "not offered", ["offered", "not offered"]),
            "count": compare(R, lambda r: r["week"]["k"], [2, 3, 4, 5]),
        },
        "chose_less_share": round(float(np.mean([r["chose_less"] for r in R if r["week"]["pref"]])), 3),
        "last_message_by_count": marginal_by_count(R),
        "who_gets_the_last_message": policies(R, bought, reach),
    }
    (ROOT / "results" / f"s2_{tag}_report.json").write_text(json.dumps(report, indent=1))
    L = [f"## Season 2 ({tag} run): value per household against silence, KRW", "",
         f"A lost contact is priced at {report['reach_value']:,} KRW ({REACH_WEEKS} weeks of the weekly gain per customer, "
         f"{report['weekly_gain_per_household']} KRW).", ""]
    names = {"discount": "Test 2: 10% coupon or useful content", "tone": "Test 3: tone", "channel": "Test 3: channel",
             "preference": "Test 5: let customers choose less", "count": "Test 4: messages in the week"}
    for key, title in names.items():
        L += [f"### {title}", "", "| Arm | Households | Value per household (95% range) | Click | Unsubscribe | Messages sent |", "|---|---|---|---|---|---|"]
        for a in report["tests"][key]:
            L.append(f"| {a['arm']} | {a['households']} | {a['value_per_household']:+,} ({a['ci95'][0]:+,} to {a['ci95'][1]:+,}) | "
                     f"{a['click_rate']:.0%} | {a['unsub_rate']:.0%} | {a['messages_sent']} |")
        L.append("")
    L += [f"Households offered the choice who chose one weekly summary: {report['chose_less_share']:.0%}.", "",
          "### Test 4: value of the last message, by the size of the week", "", "| Messages planned | Households | Last message value (95% range) |", "|---|---|---|"]
    for r in report["last_message_by_count"]:
        L.append(f"| {r['messages_in_week']} | {r['households']} | {r['last_message_value']:+,} ({r['ci95'][0]:+,} to {r['ci95'][1]:+,}) |")
    P = report["who_gets_the_last_message"]
    if P:
        L += ["", "### Test 1: who should get the last message? (value per 1,000 reachable households, KRW)", "",
              "| Policy | Value |", "|---|---|"] + [f"| {k} | {v:+,} |" for k, v in P["value_per_1000_eligible"].items()]
        L += ["", f"True value of the last message per household, by segment: {P['true_uplift_by_segment']}. "
              f"What the brand's own test says: {P['brand_estimate_by_segment']}."]
    L += ["", "Simulation. Purchases follow a hand-written rule; the arms are the agents' own reactions."]
    print("\n".join(L))


if __name__ == "__main__":
    main()
