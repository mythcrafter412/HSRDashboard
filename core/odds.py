"""
Pull odds, using the same method as the Fribbels warp planner:
https://github.com/fribbels/hsr-optimizer (src/lib/tabs/tabWarp)

Instead of comparing the pool against an average cost, build the full
probability of every possible total cost, then read off the chance that the
pool covers it. Pure Python on purpose -- the app has no dependencies.

A "cost table" here is a list where table[k] = chance of costing exactly k SP.
"""

# Adjustable settings. These live in data/state.json under config -> odds and
# can be changed with 'dashboard odds set ...'. All values are percentages.
DEFAULT_ODDS = {
    "char_win_rate":    56.25,   # chance a character 5-star is the featured one
    "lc_win_rate":      78.125,  # same, for the light cone banner
    "starlight_refund": 7.5,     # passes returned via Starlight (0 / 4 / 7.5 / 11)
}

# base = normal 5-star rate, soft = last pull before soft pity starts,
# step = extra rate per pull after that, cap = hard pity
BANNERS = {
    "char": {"base": 0.006, "soft": 73, "step": 0.06, "cap": 90},
    "lc":   {"base": 0.008, "soft": 65, "step": 0.07, "cap": 80},
}


def get_odds_config(state):
    """Saved odds settings, with defaults filled in for anything missing."""
    saved = state.get("config", {}).get("odds", {})
    return {**DEFAULT_ODDS, **saved}


def get_safe_lines(state):
    """
    Odds needed for a row to count as safe: the player's own win rate on that
    banner. Follows the pull history, or whatever 'dashboard luck set' says.
    """
    luck = state.get("luck", {})
    return {"char": luck.get("win_rate", 55.0), "lc": luck.get("lc_win_rate", 75.0)}


def five_star_table(kind, pity=0):
    """Chance that the next 5-star takes exactly k more pulls, from `pity`."""
    banner = BANNERS[kind]
    table  = [0.0]
    alive  = 1.0
    for pull in range(pity + 1, banner["cap"] + 1):
        if pull == banner["cap"]:
            rate = 1.0
        else:
            rate = min(1.0, banner["base"] + max(0, pull - banner["soft"]) * banner["step"])
        table.append(alive * rate)
        alive *= 1.0 - rate
    return table


def combine(a, b):
    """Cost table for paying cost `a` and then cost `b`."""
    result = [0.0] * (len(a) + len(b) - 1)
    for i, chance_a in enumerate(a):
        if chance_a == 0.0:
            continue
        for j, chance_b in enumerate(b):
            result[i + j] += chance_a * chance_b
    return result


def featured_table(kind, win_rate, pity=0, guaranteed=False):
    """Cost table for ONE featured copy, including a possible lost 50/50."""
    first = five_star_table(kind, pity)
    if guaranteed:
        return first
    win    = win_rate / 100.0
    result = [chance * (1.0 - win) for chance in combine(first, five_star_table(kind))]
    for i, chance in enumerate(first):
        result[i] += chance * win
    return result


def copies_table(kind, win_rate, copies, pity=0, guaranteed=False):
    """
    Cost table for several featured copies. Pity and guarantee only apply to
    the first copy: every copy ends on a featured 5-star, which resets both.
    """
    table = featured_table(kind, win_rate, pity, guaranteed)
    if copies > 1:
        fresh = featured_table(kind, win_rate)
        for _ in range(copies - 1):
            table = combine(table, fresh)
    return table


def average_cost(table):
    return sum(cost * chance for cost, chance in enumerate(table))


def chance_within(table, budget):
    """Chance (0-100) that the total cost is `budget` SP or less."""
    if budget < 0:
        return 0.0
    return min(100.0, sum(table[:budget + 1]) * 100.0)


def with_refund(sp, refund):
    """Add the passes that come back as Starlight while spending `sp`."""
    return sp + int(max(0, sp) * refund / 100.0)
