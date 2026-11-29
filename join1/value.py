"""Is a message worth sending, or does it destroy value compared with silence?

Value of a week of messages, against the same week in silence:

  net = (purchases caused - purchases destroyed) x margin per order
        - sending cost
        - customers who unsubscribed x value of a reachable customer

The last term is the hard one: a customer who opts out still shops, but can no
longer be reached. Here it is valued with the run's own figure: what the
messages add per customer and per week, over a horizon of weeks. So the script
also gives the break-even horizon: past how many weeks of reachability does
losing a contact cost more than the week brought?

Then the question a brand can actually answer: how big must the silent group
be to see an effect of this size at all? (power calculation)

Every parameter below is a benchmark or an assumption, named and sourced.
This is a simulation: the purchase rule is hand-written (join1/measure.py), so
the figures show a method, not a market truth.

Usage:
  python join1/value.py          # latest live run, else the dry run
"""

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import join1.measure as M  # noqa: E402
from agents.population import population_from_meta  # noqa: E402

# BENCHMARKS (sourced) and ASSUMPTIONS (flagged), all in KRW, VAT excluded.
BASKET_KRW = 40_000      # ASSUMPTION. Floor of reference: Kurly's free delivery starts at 20,000 KRW.
GROSS_MARGIN = 0.311     # E-mart, consolidated gross margin, Q3 2025 (IR presentation, 11 Nov 2025).
COST_KRW = {             # cost of one message
    "kakao": 30.0,       # brand message, 25 (channel friend) to 35 (non-friend): Hackle price list, Jan 2026
    "push": 0.55,        # app push: LG U+ Message Hub price list (VAT included)
    "email": 0.0,        # ~0: Ncloud Outbound Mailer is free under 1,000 a month; marginal cost negligible
}
HORIZONS = (13, 26, 52)  # weeks of reachability lost with an unsubscribe (assumption: a quarter to a year)
SOURCES = {
    "basket": "assumption; floor: Kurly free delivery from 20,000 KRW",
    "gross_margin": "E-mart Q3 2025 IR, consolidated gross margin 31.1%",
    "kakao": "Hackle message price list, January 2026 (brand message 25-35 KRW)",
    "push": "LG U+ Message Hub price list (0.55 KRW, VAT incl.)",
    "email": "Ncloud Outbound Mailer, free under 1,000 a month",
}


def load(tag=None):
    out = ROOT / "results"
    tag = tag or ("live" if (out / "join1_live_reactions.json").exists() else "dry")
    reactions = json.loads((out / f"join1_{tag}_reactions.json").read_text())
    meta = json.loads((out / f"join1_{tag}_meta.json").read_text())
    messages = json.loads((ROOT / "join1" / "messages.json").read_text())
    return tag, population_from_meta(meta), reactions, meta, messages


def margin(basket=BASKET_KRW, gross=GROSS_MARGIN):
    return basket * gross


def expected_truth(agents, reactions, rule, drop=None):
    """Purchases caused and destroyed among messaged customers, averaged over the
    purchase dice (exact, no simulation). This is the value of the week as played;
    a single draw of the dice (truth_net) can land far from it with 241 customers.
    """
    by = {}
    for r in reactions:
        if r["message"] != drop:
            by.setdefault(r["agent"], []).append(r)
    caused = destroyed = 0.0
    for a in agents:
        if a.holdout:
            continue
        rs = by.get(a.id, [])
        if a.would_buy_anyway:
            destroyed += (1 - M.EXIT_KEEP) if any(r.get("exited") for r in rs) else 0.0
            continue
        lift = M.CLICK_LIFT * (0.5 + a.relationship_capital)
        clicks = sum(r["action"] == "open_and_click" for r in rs)
        if rule == "v1":
            caused += min(lift, 1 - M.BASE_BUY) if clicks else 0.0
        else:
            caused += (1 - M.BASE_BUY) * (1 - (1 - lift) ** clicks)
    return caused, destroyed


def truth_net(agents, reactions, seed, rule, drop=None):
    """Purchases caused minus destroyed among messaged customers, for the run's one draw of the dice."""
    caused = destroyed = 0
    for r in M.per_agent(agents, reactions, seed, rule, drop):
        if r["holdout"]:
            continue
        caused += r["treated"] and not r["silence"]
        destroyed += r["silence"] and not r["treated"]
    return caused, destroyed


def sends(reactions, messages, message_id=None):
    """Messages actually delivered, and their cost, for one message or the week."""
    channel = {m["id"]: m["channel"] for m in messages}
    n, cost = 0, 0.0
    for r in reactions:
        if r["action"] == "not_sent" or (message_id and r["message"] != message_id):
            continue
        n += 1
        cost += COST_KRW[channel[r["message"]]]
    return n, cost


def exits(reactions, message_id=None):
    return sum(1 for r in reactions if r.get("exited") and (message_id is None or r["message"] == message_id))


def week_value(agents, reactions, meta, messages, basket=BASKET_KRW, gross=GROSS_MARGIN, horizons=HORIZONS):
    rule = meta.get("purchase_rule", "v1")
    caused, destroyed = expected_truth(agents, reactions, rule)
    drawn = truth_net(agents, reactions, meta["seed"], rule)
    messaged = sum(not a.holdout for a in agents)
    n_sent, cost = sends(reactions, messages)
    n_exit = exits(reactions)
    m = margin(basket, gross)
    before_exits = (caused - destroyed) * m - cost
    weekly_per_customer = before_exits / messaged
    out = {"rule": rule, "messaged": messaged, "caused": round(caused, 2), "destroyed": round(destroyed, 2),
           "drawn_caused": drawn[0], "drawn_destroyed": drawn[1],
           "margin_per_order": round(m), "messages_sent": n_sent, "sending_cost": round(cost),
           "exits": n_exit, "net_before_exits": round(before_exits),
           "weekly_net_per_customer": round(weekly_per_customer, 1),
           "by_horizon": {}}
    for h in horizons:
        lost = n_exit * max(weekly_per_customer, 0) * h
        out["by_horizon"][str(h)] = round(before_exits - lost)
    if before_exits <= 0:
        out["verdict"] = "destroys value before counting unsubscribes"
    elif n_exit == 0:
        out["verdict"] = "creates value: nobody left"
    else:
        out["breakeven_contact_value"] = round(before_exits / n_exit)
        out["breakeven_weeks"] = round(before_exits / n_exit / weekly_per_customer, 1)
        out["verdict"] = (f"creates value only if a reachable customer is worth less than "
                          f"{out['breakeven_contact_value']:,} KRW ({out['breakeven_weeks']} weeks)")
    return out


def per_message(agents, reactions, meta, messages, basket=BASKET_KRW, gross=GROSS_MARGIN):
    """Each message's own value: truth by removing it, and the brand's estimate
    from the per-message silent group when the run had one."""
    rule = meta.get("purchase_rule", "v1")
    seed = meta["seed"]
    m = margin(basket, gross)
    c_all, d_all = expected_truth(agents, reactions, rule)
    rows_all = {r["agent"]: r for r in M.per_agent(agents, reactions, seed, rule)}
    out = []
    for msg in messages:
        k = msg["id"]
        c, d = expected_truth(agents, reactions, rule, drop=k)
        marginal = round((c_all - d_all) - (c - d), 2)
        n, cost = sends(reactions, messages, k)
        ex = exits(reactions, k)
        row = {"message": k, "channel": msg["channel"], "sent": n, "cost": round(cost),
               "exits": ex, "true_marginal_purchases": marginal,
               "net_before_exits": round(marginal * m - cost)}
        # Brand side: among customers still reachable at this message, those who got it
        # against those it was withheld from at random.
        got = [r["agent"] for r in reactions if r["message"] == k and r["action"] != "not_sent"]
        held = [r["agent"] for r in reactions if r["message"] == k and r.get("withheld")]
        if len(held) >= 20 and got:
            pg = sum(rows_all[a]["treated"] for a in got) / len(got)
            ph = sum(rows_all[a]["treated"] for a in held) / len(held)
            est = (pg - ph) * len(got)
            se = math.sqrt(pg * (1 - pg) / len(got) + ph * (1 - ph) / len(held)) * len(got)
            row["brand_estimate"] = round(est, 1)
            row["brand_ci95"] = [round(est - 1.96 * se, 1), round(est + 1.96 * se, 1)]
            row["withheld"] = len(held)
        out.append(row)
    if rule == "v1":
        for row in out:
            row["note"] = "rule v1: the first clicked message takes all the credit"
    return out


def n_per_arm(p, lift, alpha_z=1.96, power_z=0.84):
    """Customers needed in EACH group to detect an absolute lift in purchase rate."""
    if lift <= 0:
        return math.inf
    return math.ceil(2 * (alpha_z + power_z) ** 2 * p * (1 - p) / lift ** 2)


def min_detectable_lift(p, n_t, n_c, alpha_z=1.96, power_z=0.84):
    return (alpha_z + power_z) * math.sqrt(p * (1 - p) * (1 / n_t + 1 / n_c))


def power_table(agents, reactions, meta):
    rows = M.per_agent(agents, reactions, meta["seed"], meta.get("purchase_rule", "v1"))
    t = [r for r in rows if not r["holdout"]]
    c = [r for r in rows if r["holdout"]]
    p = sum(r["treated"] for r in t) / len(t)
    caused, destroyed = expected_truth(agents, reactions, meta.get("purchase_rule", "v1"))
    true_lift = (caused - destroyed) / len(t)
    out = {"purchase_rate": round(p, 3), "true_lift_points": round(100 * true_lift, 2),
           "n_per_arm_for_true_lift": n_per_arm(p, true_lift) if true_lift > 0 else None,
           "this_run": {"messaged": len(t), "silent": len(c)},
           "min_detectable_lift_points": round(100 * min_detectable_lift(p, len(t), len(c)), 1) if c else None,
           "n_per_arm_by_lift": {f"{x} pt": n_per_arm(p, x / 100) for x in (1, 2, 5, 10)}}
    return out


def sensitivity(agents, reactions, meta, messages):
    """Share of plausible settings where the week creates value. The sign, not the figure."""
    saved = (M.CLICK_LIFT, M.EXIT_KEEP, COST_KRW["kakao"])
    grid, positive = [], 0
    try:
        for lift in (0.10, 0.25, 0.40):
            for keep in (0.5, 0.7, 0.9):
                for kakao in (25.0, 35.0):
                    M.CLICK_LIFT, M.EXIT_KEEP, COST_KRW["kakao"] = lift, keep, kakao
                    for basket in (20_000, 40_000, 60_000):
                        for gross in (0.25, 0.311):
                            v = week_value(agents, reactions, meta, messages, basket, gross)
                            for h, net in v["by_horizon"].items():
                                grid.append(net)
                                positive += net > 0
    finally:
        M.CLICK_LIFT, M.EXIT_KEEP, COST_KRW["kakao"] = saved
    return {"settings": len(grid), "share_creating_value": round(positive / len(grid), 2),
            "net_min": min(grid), "net_max": max(grid),
            "varied": "click lift 0.10-0.40, exit keep 0.5-0.9, kakao 25-35, basket 20-60k, "
                      "margin 25-31.1%, horizon 13-52 weeks"}


def main():
    tag, agents, reactions, meta, messages = load()
    week = week_value(agents, reactions, meta, messages)
    msgs = per_message(agents, reactions, meta, messages)
    reach = max(week["weekly_net_per_customer"], 0) * 26      # a lost contact, priced at half a year
    for r in msgs:
        r["net_with_exits_26w"] = round(r["net_before_exits"] - r["exits"] * reach)
    power = power_table(agents, reactions, meta)
    sens = sensitivity(agents, reactions, meta, messages)
    report = {"run": tag, "week": week, "messages": msgs, "power": power, "sensitivity": sens,
              "parameters": {"basket": BASKET_KRW, "gross_margin": GROSS_MARGIN, "cost": COST_KRW,
                             "horizons": HORIZONS, "sources": SOURCES}}
    (ROOT / "results" / f"value_{tag}_report.json").write_text(json.dumps(report, indent=1))

    L = [f"## Value of the messages against silence ({tag} run, purchase rule {week['rule']})", "",
         f"- Margin per order: {week['margin_per_order']:,} KRW. Sending cost of the week: "
         f"{week['sending_cost']:,} KRW for {week['messages_sent']} messages.",
         f"- Truth, averaged over the purchase dice: {week['caused']} purchases caused, {week['destroyed']} destroyed "
         f"(this run's single draw: {week['drawn_caused']} and {week['drawn_destroyed']}); "
         f"{week['exits']} customers unsubscribed.",
         f"- Net before unsubscribes: {week['net_before_exits']:,} KRW. Verdict: {week['verdict']}.",
         "", "| Message | Channel | Sent | Cost (KRW) | Unsubscribes | True extra purchases | Net, unsubscribes at 26 weeks (KRW) | Brand estimate (95% range) |",
         "|---|---|---|---|---|---|---|---|"]
    for r in msgs:
        est = f"{r['brand_estimate']} ({r['brand_ci95'][0]} to {r['brand_ci95'][1]})" if "brand_estimate" in r else "no silent group"
        L.append(f"| {r['message']} | {r['channel']} | {r['sent']} | {r['cost']:,} | {r['exits']} | "
                 f"{r['true_marginal_purchases']} | {r['net_with_exits_26w']:,} | {est} |")
    L += ["", f"- Purchase rate {power['purchase_rate']:.0%}, true lift {power['true_lift_points']} points. "
          f"To detect it: {power['n_per_arm_for_true_lift'] or 'n/a'} customers per group "
          f"(this run: {power['this_run']['messaged']} messaged, {power['this_run']['silent']} silent; "
          f"smallest detectable lift {power['min_detectable_lift_points']} points).",
          f"- Sensitivity: the week creates value in {sens['share_creating_value']:.0%} of "
          f"{sens['settings']} plausible settings ({sens['varied']}).",
          "", "Simulation. Purchases follow a hand-written rule; benchmarks and assumptions are listed in join1/value.py."]
    print("\n".join(L))


if __name__ == "__main__":
    main()
