"""Population of fictional customer agents.

Every agent gets hidden traits drawn at random from a fixed seed. The traits
are locked before any message is sent, so the brand can never "see" them:
only the agent's reactions are observable.

Each agent is one household of the district, seen through its householder
(가구주), who does the shopping. Two population versions exist:

  "kosis-2025" (default since 28 Nov 2026): district, householder age band and
      household type are drawn together from the 2025 census counts of the six
      districts (KOSIS table DT_1JC1517, saved in data/kosis_households_2025.json).
  "uniform": the placeholder used up to the run of 28 Nov 2026, kept so that
      past runs rebuild exactly the agents they were run with.

Every run records its version in results/join1_<tag>_meta.json ("population");
a meta file without it means "uniform".
"""

import json
import random
from dataclasses import dataclass, asdict
from pathlib import Path

POPULATION = "kosis-2025"
KOSIS_FILE = Path(__file__).resolve().parent.parent / "data" / "kosis_households_2025.json"

AGE_BANDS = ["20s", "30s", "40s", "50s", "60+"]
HOUSEHOLDS = ["lives alone", "couple", "family with kids", "with parents"]   # "uniform" version only
# "kosis-2025" household types, from the census columns (see kosis_cells below).
KOSIS_HOUSEHOLDS = ["lives alone", "lives with a partner", "lives with a partner and children",
                    "single parent living with children", "three generations under one roof",
                    "shares a home with relatives or others"]
DISTRICTS = ["Mapo-gu", "Gangnam-gu", "Nowon-gu", "Seongdong-gu", "Gwanak-gu", "Songpa-gu"]
LIFE_MOMENTS = [
    "nothing special this week",
    "just moved to a new apartment",
    "payday was yesterday",
    "preparing for an exam",
    "a friend's wedding next weekend",
    "busy period at work, little free time",
    "recovering from a cold",
]


@dataclass
class Agent:
    id: str
    age_band: str
    household: str
    district: str
    price_sensitivity: float   # 0 = ignores price, 1 = only buys on promo
    relationship_capital: float  # hidden: how much the agent trusts the brand
    message_fatigue: float     # 0 = enjoys messages, 1 = hates being contacted
    would_buy_anyway: bool     # hidden ground truth for the Silence Test
    life_moment: str
    holdout: bool = False      # silent control group: receives no message at all

    def brief(self) -> str:
        """Persona text given to the model. Numbers become plain words."""
        def level(x):
            return "low" if x < 0.34 else "medium" if x < 0.67 else "high"
        if self.message_fatigue > 0.66:
            tolerance = ("very low: your phone is flooded with brand notifications, and you "
                         "routinely unsubscribe from or mute brands that contact you too often")
        elif self.message_fatigue > 0.33:
            tolerance = "medium: a few messages are fine, repeated pushes annoy you"
        else:
            tolerance = "high: you don't mind brand messages"
        return (
            f"You are a fictional resident of {self.district}, Seoul, in your {self.age_band}, "
            f"{self.household}. Price sensitivity: {level(self.price_sensitivity)}. "
            f"Trust in the brand 'Haneul Market': {level(self.relationship_capital)}. "
            f"Tolerance for marketing messages: {tolerance}. "
            f"You {'were already planning' if self.would_buy_anyway else 'had no plan'} "
            f"to shop at Haneul Market this week. This week: {self.life_moment}."
        )


def kosis_cells() -> tuple[list[tuple[str, str, str]], list[int]]:
    """(district, age band, household type) cells and their 2025 household counts.

    Householders aged 20 and over only. Five-year age groups are added into the
    page's ten-year bands (60+ = 60 to 85+). Household types:
      lives alone          = 1인가구 (T600)
      with a partner       = 1세대 부부 (T210)
      partner and children = 2세대 부부+미혼자녀 (T310)
      single parent        = 2세대 부+미혼자녀 (T320) + 모+미혼자녀 (T330)
      three generations    = 3세대가구 계 (T400)
      relatives or others  = 일반가구 (T100) minus the five above
    A value KOSIS suppresses (X, null in the file) counts as 0.
    """
    doc = json.loads(KOSIS_FILE.read_text())
    band_of = {"20": "20s", "25": "20s", "30": "30s", "35": "30s", "40": "40s",
               "45": "40s", "50": "50s", "55": "50s"}
    cells, weights = {}, {}
    for district in DISTRICTS:
        for age, row in zip(doc["householder_age"], doc["districts"][district]["rows"]):
            band = band_of.get(age[:2], "60+")
            total, couple, kids, father, mother, three, alone = (v or 0 for v in row)
            counts = [alone, couple, kids, father + mother, three,
                      total - (alone + couple + kids + father + mother + three)]
            for household, c in zip(KOSIS_HOUSEHOLDS, counts):
                key = (district, band, household)
                weights[key] = weights.get(key, 0) + c
    keys = [k for k in weights if weights[k] > 0]
    return keys, [weights[k] for k in keys]


def make_population(n: int, seed: int, holdout_share: float = 0.0,
                    population: str = POPULATION) -> list[Agent]:
    if population not in ("uniform", "kosis-2025"):
        raise ValueError(f"unknown population version: {population}")
    rng = random.Random(seed)
    # Separate stream: adding a control group never changes anyone's traits.
    holdout_rng = random.Random(seed + 7)
    if population == "kosis-2025":
        cells, weights = kosis_cells()
    agents = []
    for i in range(n):
        capital = rng.random()
        if population == "uniform":
            age_band, household, district = rng.choice(AGE_BANDS), rng.choice(HOUSEHOLDS), rng.choice(DISTRICTS)
        else:
            district, age_band, household = rng.choices(cells, weights)[0]
        agents.append(Agent(
            id=f"a{i:03d}",
            age_band=age_band,
            household=household,
            district=district,
            price_sensitivity=round(rng.random(), 2),
            relationship_capital=round(capital, 2),
            message_fatigue=round(rng.random(), 2),
            # loyal agents are more likely to buy without being pushed
            would_buy_anyway=rng.random() < 0.15 + 0.5 * capital,
            life_moment=rng.choice(LIFE_MOMENTS),
            holdout=holdout_rng.random() < holdout_share,
        ))
    return agents


def population_from_meta(meta: dict) -> list[Agent]:
    """The agents a saved run was played with, rebuilt from its meta file."""
    return make_population(meta["agents"], meta["seed"], meta.get("holdout", 0.0),
                           meta.get("population", "uniform"))


if __name__ == "__main__":
    print(json.dumps([asdict(a) for a in make_population(3, seed=42)], indent=2))
