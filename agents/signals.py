"""What the brand can observe about a customer's life, as opposed to the life itself.

The agent's life moment ("just moved to a new apartment") is hidden: no brand
sees it. What a grocer can see is a side effect, such as a new delivery
address on the next order. That signal is imperfect both ways:

  - not every mover tells the shop (no order yet, same address kept on file);
  - some address changes are not moves (a gift sent elsewhere, a new office).

ASSUMPTIONS (hand-written, to be challenged; no public benchmark found):
"""

import random

NEW_ADDRESS_RECALL = 0.60   # share of recent movers whose new address the brand sees
NEW_ADDRESS_FALSE = 0.02    # share of other customers whose address changes for another reason
MOVED = "just moved to a new apartment"


def new_address_signal(agents, seed: int) -> dict[str, bool]:
    """agent id -> does the brand see a new delivery address this week.

    Own random stream (seed + 11): adding the signal changes no trait, no
    reaction and no purchase of any run.
    """
    rng = random.Random(seed + 11)
    out = {}
    for a in agents:
        u = rng.random()
        out[a.id] = u < (NEW_ADDRESS_RECALL if a.life_moment == MOVED else NEW_ADDRESS_FALSE)
    return out
