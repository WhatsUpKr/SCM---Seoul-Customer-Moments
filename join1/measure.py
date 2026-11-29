"""Measurement check: does the method find the truth?

In this world the truth is known: every agent carries a hidden flag,
"would buy anyway". So we can compare three numbers that a real CRM team
can never line up side by side:

  1. click attribution : purchases by people who clicked a message
  2. holdout estimate  : purchase rate of messaged agents minus the silent
                         control group (only if the run had a holdout)
  3. the truth         : purchases that happened BECAUSE of the messages,
                         minus purchases the messages destroyed

This script proves nothing about real customers. The purchase rule below is
an assumption written by hand. What it tests is the measurement method:
when the truth is known, which estimate lands closest?

Usage:
  python join1/measure.py            # uses the live run if present, else the dry run
"""

import json
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from agents.population import population_from_meta  # noqa: E402

# ASSUMPTIONS (hand-written purchase rule, to be challenged):
BASE_BUY = 0.03        # someone with no plan still shops this week
CLICK_LIFT = 0.25      # extra chance when a message was clicked, scaled by trust
EXIT_KEEP = 0.70       # a planner who unsubscribed in annoyance still shops 70% of the time
MESSAGE_SLOTS = 5      # per-message dice drawn for every agent (rule v2), used or not

# Two versions of the rule. Each run records its own in its meta file ("purchase_rule");
# a run without one used v1 and is always rebuilt with it.
#   v1: one die per agent. Any click raises the chance of the weekly shop once, so the
#       first clicked message takes all the credit and the others are worth zero.
#   v2: the same weekly shop, but each clicked message rolls its own die. Messages still
#       compete for one shop (a grocer's week has one big basket), and the value of each
#       one can be read by removing it.


def outcomes(agent, rs, u, rule="v1", message_dice=None, order=None):
    """Return (buys_in_silence, buys_with_messages, clicked) for one agent, same dice u."""
    silence = agent.would_buy_anyway or u < BASE_BUY
    clicked = any(r["action"] == "open_and_click" for r in rs)
    exited = any(r.get("exited") for r in rs)
    lift = CLICK_LIFT * (0.5 + agent.relationship_capital)
    if agent.would_buy_anyway:
        treated = (u < EXIT_KEEP) if exited else True
    elif rule == "v1":
        treated = u < BASE_BUY + (lift if clicked else 0.0)
    else:
        treated = u < BASE_BUY or any(
            r["action"] == "open_and_click" and message_dice[order.index(r["message"])] < lift
            for r in rs)
    return silence, treated, clicked


def message_order(reactions):
    """Message ids in the order the week sent them."""
    order = []
    for r in reactions:
        if r["message"] not in order:
            order.append(r["message"])
    return order


def per_agent(agents, reactions, seed, rule="v1", drop=None):
    """One row per agent: what it buys in a silent week and in the messaged week.

    Single source for measure() and for the replay page (viewer/build.py), so
    the page can never show a purchase the report does not count.
    drop: a message id to remove from the week (rule v2 leave-one-out; the
    reactions to later messages are kept as played, an approximation).
    """
    dice = random.Random(seed + 2)
    mdice = random.Random(seed + 17)   # own stream: v2 never moves the v1 dice
    order = message_order(reactions)
    by_agent = {}
    for r in reactions:
        if r["message"] != drop:
            by_agent.setdefault(r["agent"], []).append(r)
    rows = []
    for a in agents:
        u = dice.random()
        md = [mdice.random() for _ in range(MESSAGE_SLOTS)]
        silence, treated, clicked = outcomes(a, by_agent.get(a.id, []), u, rule, md, order)
        rows.append({"agent": a.id, "holdout": a.holdout, "silence": bool(silence),
                     "treated": bool(treated), "clicked": bool(clicked)})
    return rows


def measure(agents, reactions, seed, rule="v1"):
    treated_n = holdout_n = buy_t = buy_h = click_buy = caused = destroyed = 0
    for row in per_agent(agents, reactions, seed, rule):
        silence, treated, clicked = row["silence"], row["treated"], row["clicked"]
        if row["holdout"]:
            holdout_n += 1
            buy_h += silence
            continue
        treated_n += 1
        buy_t += treated
        click_buy += treated and clicked
        caused += treated and not silence
        destroyed += silence and not treated
    report = {
        "messaged_agents": treated_n, "silent_agents": holdout_n,
        "purchases_messaged": buy_t,
        "click_attributed": click_buy,
        "truth_caused": caused, "truth_destroyed": destroyed,
        "truth_net": caused - destroyed,
        "holdout_estimate": None,
    }
    if holdout_n >= 20 and treated_n:
        pt, ph = buy_t / treated_n, buy_h / holdout_n
        est = (pt - ph) * treated_n
        # 95% margin, normal approximation for two proportions, in purchases.
        margin = 1.96 * math.sqrt(pt * (1 - pt) / treated_n + ph * (1 - ph) / holdout_n) * treated_n
        report["holdout_estimate"] = round(est, 1)
        report["holdout_ci95"] = [round(est - margin, 1), round(est + margin, 1)]
        # The decision this run can support: is click attribution compatible with the silent group?
        report["click_outside_ci95"] = not (est - margin <= click_buy <= est + margin)
    return report


def main():
    out = ROOT / "results"
    tag = "live" if (out / "join1_live_reactions.json").exists() else "dry"
    reactions = json.loads((out / f"join1_{tag}_reactions.json").read_text())
    meta_path = out / f"join1_{tag}_meta.json"
    meta = json.loads(meta_path.read_text()) if meta_path.exists() else \
        {"agents": len({r["agent"] for r in reactions}), "seed": 42, "holdout": 0.0}
    agents = population_from_meta(meta)
    rep = measure(agents, reactions, meta["seed"], meta.get("purchase_rule", "v1"))
    rep["run"] = tag
    (out / f"measure_{tag}_report.json").write_text(json.dumps(rep, indent=1))
    lines = [
        f"## Measurement check ({tag} run, {rep['messaged_agents']} messaged, {rep['silent_agents']} silent)", "",
        f"- Click attribution credits the messages with **{rep['click_attributed']}** purchases.",
        f"- The truth: the messages caused **{rep['truth_caused']}** and destroyed "
        f"**{rep['truth_destroyed']}** (net {rep['truth_net']}).",
        ("- Holdout estimate: **" + str(rep["holdout_estimate"]) + "** net purchases."
         if rep["holdout_estimate"] is not None
         else "- Holdout estimate: not available (this run had no silent group of 20+ agents)."),
        *([f"- 95% range of the holdout estimate: {rep['holdout_ci95'][0]} to {rep['holdout_ci95'][1]}. "
           + ("Click attribution falls outside it: the silent group is enough to reject it, "
              "not to size the lift." if rep["click_outside_ci95"] else
              "Click attribution falls inside it: this silent group cannot tell them apart.")]
          if rep.get("holdout_ci95") else []),
        "", "Simulation. The purchase rule is a hand-written assumption (see the top of this file).",
    ]
    print("\n".join(lines))


if __name__ == "__main__":
    main()
