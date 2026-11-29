"""At what size can a brand's silence test see what its messages really do?

Adding AI agents to find out would cost hundreds of thousands of model calls.
Instead, this script builds large populations out of the run itself: each
synthetic customer copies the traits and the week of reactions of one of the
run's messaged agents (drawn with replacement), then gets fresh dice for the
weekly shop and for the silent group. No model call, no cost.

What it can show: how the brand's estimate tightens around the truth as the
base grows, and how often a test gives a confident wrong answer.
What it cannot: new behaviour. Every synthetic customer behaves like one of
the run's 241 messaged agents.

Same purchase rule as join1/measure.py (v2): one weekly shop; a planner shops
unless annoyed out (then 70%); anyone else shops at the base rate, or when a
clicked message's own die says so.

Usage:
  python join1/scale.py          # latest live run, else the dry run
"""

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import join1.measure as M  # noqa: E402
from join1.value import load  # noqa: E402

SIZES = (300, 1_000, 3_000, 10_000, 30_000, 100_000, 300_000, 1_000_000)
SHARE_SILENT = 0.2
PER_1000 = 1000


def profiles(agents, reactions):
    """One row per messaged agent: what the purchase rule needs to replay its week."""
    by = {}
    for r in reactions:
        by.setdefault(r["agent"], []).append(r)
    rows = []
    for a in agents:
        if a.holdout:
            continue
        rs = by.get(a.id, [])
        clicks = sum(r["action"] == "open_and_click" for r in rs)
        rows.append((a.would_buy_anyway, any(r.get("exited") for r in rs), clicks,
                     M.CLICK_LIFT * (0.5 + a.relationship_capital)))
    planner, exited, clicks, lift = map(np.array, zip(*rows))
    return {"planner": planner.astype(bool), "exited": exited.astype(bool),
            "clicks": clicks.astype(int), "lift": lift.astype(float)}


def one_test(prof, n, rng):
    """One brand, n customers, a random 20% kept silent. Returns per-1,000 figures."""
    i = rng.integers(0, len(prof["planner"]), n)
    planner, exited, clicks, lift = prof["planner"][i], prof["exited"][i], prof["clicks"][i], prof["lift"][i]
    silent = rng.random(n) < SHARE_SILENT
    u = rng.random(n)
    pushed = rng.random(n) < 1 - (1 - lift) ** clicks          # at least one clicked message's die fires
    base = u < M.BASE_BUY
    silence_week = planner | base
    messaged_week = np.where(planner, np.where(exited, u < M.EXIT_KEEP, True), base | pushed)
    t, s = ~silent, silent
    if s.sum() < 2 or t.sum() < 2:
        return None
    rt, rs = messaged_week[t].mean(), silence_week[s].mean()
    est = (rt - rs) * PER_1000
    se = np.sqrt(rt * (1 - rt) / t.sum() + rs * (1 - rs) / s.sum()) * PER_1000
    truth = (messaged_week[t].astype(int) - silence_week[t].astype(int)).mean() * PER_1000
    click = (messaged_week[t] & (clicks[t] > 0)).mean() * PER_1000
    return est, se, truth, click


def run(prof, sizes=SIZES, seed=7, budget=40_000_000):
    rng = np.random.default_rng(seed)
    out = []
    for n in sizes:
        reps = int(min(500, max(50, budget // n)))
        res = [r for r in (one_test(prof, n, rng) for _ in range(reps)) if r]
        est, se, truth, click = map(np.array, zip(*res))
        lo, hi = est - 1.96 * se, est + 1.96 * se
        sign = np.sign(truth.mean())
        out.append({
            "customers": n, "tests": len(res),
            "truth_per_1000": round(float(truth.mean()), 2),
            "click_per_1000": round(float(click.mean()), 1),
            "estimate_p5": round(float(np.percentile(est, 5)), 1),
            "estimate_p95": round(float(np.percentile(est, 95)), 1),
            # what the brand concludes, test by test (95% range)
            "right_sign_confident": round(float(np.mean((lo > 0) if sign > 0 else (hi < 0))), 3),
            "wrong_sign_confident": round(float(np.mean((hi < 0) if sign > 0 else (lo > 0))), 3),
            "inconclusive": round(float(np.mean((lo <= 0) & (hi >= 0))), 3),
        })
    return out


def main():
    tag, agents, reactions, meta, _ = load()
    prof = profiles(agents, reactions)
    rows = run(prof)
    report = {"run": tag, "share_silent": SHARE_SILENT, "unit": "purchases per 1,000 messaged customers",
              "source_agents": int(len(prof["planner"])), "rows": rows}
    (ROOT / "results" / f"scale_{tag}_report.json").write_text(json.dumps(report, indent=1))
    L = [f"## How big must the base be? ({tag} run, {report['source_agents']} agents resampled, "
         f"{int(SHARE_SILENT * 100)}% silent)", "",
         "| Customers | Truth /1,000 | Clicks say /1,000 | Test answers (90% of tests) | Right & confident | Wrong & confident | Inconclusive |",
         "|---|---|---|---|---|---|---|"]
    for r in rows:
        L.append(f"| {r['customers']:,} | {r['truth_per_1000']:+.1f} | {r['click_per_1000']:.0f} | "
                 f"{r['estimate_p5']:+.1f} to {r['estimate_p95']:+.1f} | {r['right_sign_confident']:.0%} | "
                 f"{r['wrong_sign_confident']:.0%} | {r['inconclusive']:.0%} |")
    L += ["", "Synthetic customers copy the run's agents; no new behaviour. No model call."]
    print("\n".join(L))


if __name__ == "__main__":
    main()
