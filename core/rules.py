from core.odds import chance_within, combine, get_odds_config, get_safe_lines, with_refund
from core.priority import NOW, compute_floors, get_sorted_priority, planned_version


GREEN  = "\033[92m"
YELLOW = "\033[93m"
RED    = "\033[91m"
DIM    = "\033[2m"
RESET  = "\033[0m"

_STATUS_MAP = {
    "SAFE":        (GREEN,  "[+]"),
    "CONTROLLED":  (GREEN,  "[+]"),
    "CONDITIONAL": (YELLOW, "[/]"),
    "ELEVATED":    (YELLOW, "[/]"),
    "BLOCKED":     (RED,    "[-]"),
    "HIGH":        (RED,    "[-]"),
    "RESOLVED":    (GREEN,  "[+]"),
    "SKIPPED":     (DIM,    "[ ]"),
    "PENDING":     (DIM,    "[ ]"),
    "UNDATED":     (DIM,    "[ ]"),
    "WARNING":     (RED,    "[!]"),
}

def fmt(status_key, label=None):
    color, symbol = _STATUS_MAP.get(status_key, ("", f"[{status_key}]"))
    text = label if label else status_key
    return f"{color}{symbol} {text}{RESET}"


def compute_affordability(state):
    """
    Work through the plan in the order the banners run, paying for each pull
    from the same pool. A character is only costed in the version they are
    available in; anyone without a version yet is listed but not costed.
    """
    from core.dashboard import compute_dashboard

    checkpoints = compute_dashboard(state)["checkpoints"]
    columns     = [NOW] + [label for label, _ in checkpoints[1:]]
    odds        = get_odds_config(state)
    safe_at     = get_safe_lines(state)

    dated, undated = [], []
    for name, entry in get_sorted_priority(state):
        version = planned_version(state, name)
        if version in columns:
            dated.append((columns.index(version), name, entry))
        else:
            undated.append((None, name, entry))
    dated.sort(key=lambda item: item[0])   # stable, so priority order holds within a version

    # Current pity goes to whichever pull happens first on each banner.
    pity        = {kind: state.get("pity", {}).get(kind, {}) for kind in ("char", "lc")}
    pity_holder = {"char": None, "lc": None}
    floors      = {}
    for _, name, entry in dated + undated:
        carried = {}
        for kind in ("char", "lc"):
            if pity_holder[kind] is None and _is_pending(entry, kind):
                pity_holder[kind] = name
                carried[kind]     = pity[kind]
        char_p, lc_p = carried.get("char", {}), carried.get("lc", {})
        floors[name] = compute_floors(
            odds,
            char_p.get("count", 0), char_p.get("guaranteed", False),
            lc_p.get("count", 0),   lc_p.get("guaranteed", False),
            target_eidolon=entry.get("target_eidolon", 0),
            target_superimposition=entry.get("target_superimposition", 1))

    # Remaining pool per column: what is left once every pull up to and
    # including that version is paid for.
    spent     = _resolved_spent(get_sorted_priority(state))
    left_high = [sp - spent for _, sp in checkpoints]
    left_low  = list(left_high)

    rows  = []
    table = [1.0]
    for column, name, entry in dated:
        for kind in ("char", "lc"):
            if not _is_pending(entry, kind):
                continue
            cost   = floors[name]
            table  = combine(table, cost[f"{kind}_table"])
            budget = with_refund(checkpoints[column][1] - spent, odds["starlight_refund"])
            chance = chance_within(table, budget)
            rows.append({"name": name, "kind": kind, "column": column, "chance": chance,
                         "status": odds_status(chance, safe_at[kind])})
            for i in range(column, len(checkpoints)):
                left_high[i] -= cost[f"{kind}_high"]
                left_low[i]  -= cost[f"{kind}_low"]

    waiting = [name for _, name, entry in undated
               if _is_pending(entry, "char") or _is_pending(entry, "lc")]

    statuses = [row["status"] for row in rows]
    if not statuses and waiting:
        risk = "UNDATED"
    elif all(s == "SAFE" for s in statuses):
        risk = "CONTROLLED"
    elif "BLOCKED" in statuses:
        risk = "HIGH"
    else:
        risk = "ELEVATED"

    return {
        "checkpoints": checkpoints,
        "rows":        rows,
        "waiting":     waiting,
        "left_high":   left_high,
        "left_low":    left_low,
        "floors":      floors,
        "pity_holder": pity_holder,
        "risk":        risk,
        "odds_config": odds,
        "safe_at":     safe_at,
    }


def _is_pending(entry, kind):
    """Still to be pulled: wanted, no result yet, and not an LC whose character was lost."""
    other = "lc" if kind == "char" else "char"
    if entry.get("type", "both") == other:
        return False
    if entry.get(f"{kind}_result") in ("won", "lost", "skip"):
        return False
    return not (kind == "lc" and entry.get("char_result") == "lost")


def odds_status(chance, safe_at):
    """[+] at or above the player's own win rate, [/] down to a coin flip, [-] below."""
    if chance >= safe_at: return "SAFE"
    if chance >= 50:      return "CONDITIONAL"
    return "BLOCKED"


def _resolved_spent(sorted_priority):
    total = 0
    for _, entry in sorted_priority:
        ptype = entry.get("type", "both")
        if ptype != "lc" and entry.get("char_result") in ("won", "lost"):
            total += entry.get("char_spent") or 0
        if ptype != "char" and entry.get("lc_result") in ("won", "lost"):
            total += entry.get("lc_spent") or 0
    return total
