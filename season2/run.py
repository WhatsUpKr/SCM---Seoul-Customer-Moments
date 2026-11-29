"""Season 2: what to send, to whom, and how often.

One run tests five questions at once. Every messaged household gets its own
week, drawn at random (own random stream, so no trait changes):

  1. Who should NOT get the next message? The last message of each week is
     withheld from a random half, so each message's own effect can be read,
     and targeting policies compared (everyone, past clickers, uplift).
  2. Discount or no discount? The week opens with an offer: a 10% coupon, or
     useful content with no discount (recipes). Same channel, same tone.
  3. How to write it in Korea? The offer is in a formal (합쇼체) or friendly
     (해요체) tone, sent as a Kakao brand message or as an LMS text, both with
     the "(광고)" label the law requires.
  4. How many messages a week? 2, 3, 4 or 5 (offer, maybe the preference
     message, then pushes).
  5. Hand the choice to the customer? Half the households get a message that
     lets them choose one weekly summary only; those who choose it get nothing
     more this week.

The persona no longer tells the model "you were planning to shop". It gives a
concrete cue instead (fridge nearly empty, or well stocked) and the model
decides what that means. Purchases follow join1/measure.py rule v2; season2/
analyse.py turns the week into value against silence.

Usage:
  python season2/run.py --dry-run --agents 400 --holdout 0.15
  Live runs: GitHub Actions only (Workload Identity Federation, no API key).
"""

import argparse
import json
import os
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from agents.population import POPULATION, make_population  # noqa: E402
from agents.fatigue import opt_out_probability  # noqa: E402
from join1.run import MODEL, MAX_TOKENS, parse_answer, refresh_github_token  # noqa: E402

MAX_CALLS = 1500
HARD_CEILING = 2000
BASE_ACTIONS = ["open_and_click", "open_only", "ignore", "unsubscribe"]
MESSAGES = json.loads((ROOT / "season2" / "messages.json").read_text())
BY_ID = {m["id"]: m for m in MESSAGES}
NUDGES = ["nudge_1", "nudge_2", "nudge_3", "nudge_4"]   # enough to fill a 5-message week without the preference message

SYSTEM = (
    "You play one fictional customer in a closed simulation. Stay in character. "
    "React to the marketing message like this real person would. Real people mostly "
    "ignore brand messages, and they unsubscribe without a second thought when a brand "
    "feels pushy or irrelevant: it takes one tap and costs nothing. Do not be polite to "
    "the brand. Unsubscribing stops all messages from this brand. "
    'Answer with JSON only: {"annoyance": integer 0-10, "action": one of the actions listed '
    'with the message, "diary": "one short sentence in English, first person, what you thought"}'
)


def persona(agent) -> str:
    """The Season 1 persona, with the shopping plan replaced by a concrete cue."""
    plan = ("You were already planning" if agent.would_buy_anyway else "You had no plan") + \
        " to shop at Haneul Market this week."
    cue = ("Your fridge is nearly empty and you will need groceries this week."
           if agent.would_buy_anyway else "Your fridge is well stocked this week.")
    text = agent.brief()
    assert plan in text, "persona sentence changed in agents/population.py"
    return text.replace(plan, cue)


def actions_for(message) -> list:
    return BASE_ACTIONS + ([message["extra_action"]] if message.get("extra_action") else [])


def assign_weeks(agents, seed: int) -> dict:
    """Each messaged agent's week: arms and planned messages. Own random stream."""
    rng = random.Random(seed + 21)
    weeks = {}
    for a in agents:
        kind, tone, ch = rng.choice(["discount", "content"]), rng.choice(["formal", "friendly"]), rng.choice(["kakao", "lms"])
        pref, k, last_withheld = rng.random() < 0.5, rng.choice([2, 3, 4, 5]), rng.random() < 0.5
        plan = [f"offer_{kind}_{tone}_{ch}"] + (["pref_center"] if pref else []) + NUDGES
        weeks[a.id] = {"offer_kind": kind, "tone": tone, "channel": ch, "pref": pref, "k": k,
                       "last_withheld": last_withheld, "plan": plan[:k]}
    return weeks


def call_model(client, text_persona, message, history, attempts=3) -> dict:
    past = "".join(f"- {h['channel']}: {h['en']} -> you chose {h['action']}\n" for h in history)
    context = (f"Messages Haneul Market already sent you this week:\n{past}\n" if past
               else "This is the first message from Haneul Market this week.\n\n")
    allowed = actions_for(message)
    for _ in range(attempts):
        resp = client.messages.create(
            model=MODEL, max_tokens=MAX_TOKENS,
            system=SYSTEM + "\n\nYour persona: " + text_persona,
            messages=[{"role": "user", "content":
                       context + f"Now you receive this {message['channel']} message:\n{message['text']}\n"
                       f"(English: {message['en']})\nPossible actions: {json.dumps(allowed)}"
                       + (" (choose_less = keep only one weekly summary from now on)" if "choose_less" in allowed else "")}],
        )
        out = parse_answer("".join(b.text for b in resp.content if b.type == "text"))
        if out is not None:
            if out.get("action") not in allowed:
                out["action"] = "invalid"
            return out
    return {"action": "error", "diary": f"unreadable answer after {attempts} attempts"}


def fake_reaction(rng, message) -> dict:
    return {"annoyance": rng.randint(0, 10), "action": rng.choice(actions_for(message)),
            "diary": f"dry run {rng.randint(0, 9999)}"}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--agents", type=int, default=30)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--holdout", type=float, default=0.15)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--max-calls", type=int, default=MAX_CALLS)
    args = p.parse_args()
    if not 0 <= args.holdout <= 0.5:
        sys.exit("Refused: --holdout must be between 0 and 0.5.")
    agents = make_population(args.agents, args.seed, args.holdout)
    weeks = assign_weeks(agents, args.seed)
    planned = sum(len(weeks[a.id]["plan"]) for a in agents if not a.holdout)
    cap = min(args.max_calls, HARD_CEILING)
    if planned > cap:
        sys.exit(f"Refused: up to {planned} calls is above the cap of {cap}.")

    client = None
    if not args.dry_run:
        if not os.environ.get("ANTHROPIC_IDENTITY_TOKEN_FILE"):
            sys.exit("No federated identity found. Run through GitHub Actions, or use --dry-run.")
        import anthropic
        client = anthropic.Anthropic()

    rng, world_rng = random.Random(args.seed), random.Random(args.seed + 1)
    reactions, last_refresh = [], 0.0
    for a in agents:
        if client and time.time() - last_refresh > 120:
            refresh_github_token()
            last_refresh = time.time()
        wk, history, text_persona = weeks[a.id], [], persona(a)
        for pos, mid in enumerate(wk["plan"]):
            m, base = BY_ID[mid], {"agent": a.id, "message": mid, "position": pos + 1}
            if a.holdout:
                reactions.append({**base, "action": "not_sent", "holdout": True})
                continue
            if any(h.get("exited") or h["action"] == "choose_less" for h in history):
                reactions.append({**base, "action": "not_sent"})
                continue
            if pos == len(wk["plan"]) - 1 and wk["last_withheld"]:
                reactions.append({**base, "action": "not_sent", "withheld": True})
                continue
            try:
                out = fake_reaction(rng, m) if args.dry_run else call_model(client, text_persona, m, history)
            except Exception as e:  # one failed call must not kill the run
                if "401" in str(e) or "authentication" in str(e).lower():
                    sys.exit(f"Authentication refused, run stopped: {str(e)[:200]}")
                out = {"action": "error", "diary": str(e)[:120]}
            prior = sum(h["channel"] == m["channel"] for h in history)
            annoyance = out.get("annoyance") if isinstance(out.get("annoyance"), (int, float)) else 5
            p_exit = opt_out_probability(m["channel"], min(max(annoyance, 0), 10) / 10, prior)
            exited = out["action"] not in ("error", "invalid") and world_rng.random() < p_exit
            reactions.append({**base, **out, "p_exit": round(p_exit, 4), "exited": exited})
            shown = "unsubscribe (wanted to, but didn't get round to it)" \
                if out["action"] == "unsubscribe" and not exited else out["action"]
            history.append({"channel": m["channel"], "en": m["en"], "action": shown, "exited": exited})

    tag = "dry" if args.dry_run else "live"
    out_dir = ROOT / "results"
    out_dir.mkdir(exist_ok=True)
    (out_dir / f"s2_{tag}_meta.json").write_text(json.dumps(
        {"agents": args.agents, "seed": args.seed, "holdout": args.holdout, "population": POPULATION,
         "purchase_rule": "v2", "persona": "cue", "optout_scenario": os.environ.get("SCM_OPTOUT", "conservative")}))
    (out_dir / f"s2_{tag}_weeks.json").write_text(json.dumps(weeks))
    (out_dir / f"s2_{tag}_reactions.json").write_text(json.dumps(reactions, indent=1, ensure_ascii=False))
    sent = [r for r in reactions if r["action"] != "not_sent"]
    bad = sum(r["action"] in ("error", "invalid") for r in sent)
    print(f"## Season 2 ({tag}): {len(sent)} messages answered, {bad} unreadable ({bad / max(len(sent), 1):.1%})")


if __name__ == "__main__":
    main()
