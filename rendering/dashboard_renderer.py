from core.dashboard import compute_dashboard
from core.odds import get_odds_config
from core.priority import get_sorted_priority
from core.rules import compute_affordability, fmt
from core.utils import display, display_list
from rendering.registry import register_view


def _pct(chance):
    """Keep near-certain and near-zero odds from reading as 100% or 0%."""
    if 0 < chance < 1:
        return "<1%"
    if 99 < chance < 99.95:
        return ">99%"
    return f"{chance:.0f}%"


def render_dashboard(state):

    data   = compute_dashboard(state)
    afford = compute_affordability(state)
    luck   = state.get("luck", {})
    odds   = get_odds_config(state)
    pity   = state.get("pity", {})
    fv     = state.get("future_versions", {})

    lines = []
    lines.append("// DASHBOARD")
    lines.append("=" * 44)
    lines.append("")

    # -------------------------
    # BASE STATE
    # -------------------------
    lines.append("// Base State")
    lines.append(f"Stellar Jade  : {data['pulls_sj']}")
    lines.append(f"Special Passes: {data['pulls_sp']}")
    lines.append(f"Converted     : {data['pulls_conv_sj']} SJ  ({data['pulls_conv_sp']} SP)")
    lines.append("")

    # -------------------------
    # PITY  (global, shared across all limited banners)
    # -------------------------
    char_p    = pity.get("char", {})
    lc_p      = pity.get("lc",   {})
    char_guar = "GUARANTEED" if char_p.get("guaranteed") else "fresh"
    lc_guar   = "GUARANTEED" if lc_p.get("guaranteed")   else "fresh"

    lines.append("// Pity  (shared across all limited banners)")
    lines.append(f"Char banner    : {char_p.get('count', 0)}/90  ({char_guar})")
    lines.append(f"LC banner      : {lc_p.get('count', 0)}/80  ({lc_guar})")
    lines.append("")

    # -------------------------
    # LUCK
    # -------------------------
    lines.append("// Luck  (your win rates set the safe line in Affordability)")
    lines.append(f"Char avg pulls : {luck.get('avg_pulls_char', 62)}")
    lines.append(f"Char win rate  : {luck.get('win_rate', 55)}%")
    lines.append(f"Char streak    : {luck.get('char_streak', 0)}")
    lines.append(f"LC avg pulls   : {luck.get('avg_pulls_lc', 50)}")
    lines.append(f"LC win rate    : {luck.get('lc_win_rate', 75)}%")
    lines.append(f"LC streak      : {luck.get('lc_streak', 0)}")
    lines.append("")

    # -------------------------
    # CLAIMABLE POOL
    # -------------------------
    lines.append("// Claimable Pool")
    lines.append(f"Total          : {data['claim_converted_total_sj']} SJ  ({data['claim_converted_total_sp']} SP)")
    lines.append("")

    # -------------------------
    # FUTURE VERSIONS
    # -------------------------
    lines.append("// Future Versions")
    if not fv:
        lines.append("None added.")
    else:
        for version, info in fv.items():
            lines.append(f"{version}:")
            if info.get("sj") is not None:
                lines.append(f"  - Stellar Jade  : {info['sj']}")
            if info.get("sp") is not None:
                lines.append(f"  - Special Passes: {info['sp']}")
            if info.get("characters"):
                lines.append(f"  - Characters    : {display_list(info['characters'])}")
            lines.append(f"  - Notes         : {info.get('notes', 'N/A')}")
    lines.append("")

    # -------------------------
    # TOTALS
    # -------------------------
    lines.append("// Total Available")
    lines.append(f"Stellar Jade  : {data['total_jade']}")
    lines.append(f"Special Passes: {data['total_passes']}")
    lines.append("")

    # -------------------------
    # CHARACTER PULL PRIORITY
    # -------------------------
    sorted_priority = get_sorted_priority(state)
    global_cp = pity.get("char", {}).get("count", 0)
    global_cg = pity.get("char", {}).get("guaranteed", False)
    global_lp = pity.get("lc",   {}).get("count", 0)
    global_lg = pity.get("lc",   {}).get("guaranteed", False)

    lines.append("// Character Pull Priority")
    lines.append("-" * 44)

    char_entries = [(n, e) for n, e in sorted_priority if e.get("type", "both") != "lc"]

    if not char_entries:
        lines.append("No characters in priority list.")
    else:
        total_char_high = 0
        total_char_low  = 0

        for name, entry in char_entries:
            order   = entry.get("order", "?")
            result  = entry.get("char_result")
            spent   = entry.get("char_spent")
            floors  = afford["floors"][name]

            if name == afford["pity_holder"]["char"]:
                pity_str = f"pity: {global_cp}/90  {global_cg and 'GUARANTEED' or 'fresh'}"
            else:
                pity_str = "pity: 0/90  fresh"

            if result in ("won", "lost"):
                s = f"spent: {spent} SP" if spent else "spent: ?"
                lines.append(f"{order}. {display(name):<18}  RESOLVED  ({s} -- 50/50: {result})")
                total_char_high += spent or 0
                total_char_low  += spent or 0
            elif result == "skip":
                lines.append(f"{order}. {display(name):<18}  [ ] SKIPPED")
            else:
                lines.append(f"{order}. {display(name):<18}  high: {floors['char_high']:>3} SP  low: {floors['char_low']:>3} SP    [{pity_str}]")
                total_char_high += floors["char_high"]
                total_char_low  += floors["char_low"]

        lines.append("-" * 44)
        lines.append(f"   {'Total Required':<18}  high: {total_char_high:>3} SP  low: {total_char_low:>3} SP")

    lines.append("")

    # -------------------------
    # LC PULL PRIORITY
    # -------------------------
    lines.append("// LC Pull Priority")
    lines.append("-" * 44)

    lc_entries = [(n, e) for n, e in sorted_priority if e.get("type", "both") != "char"]

    if not lc_entries:
        lines.append("No characters in priority list.")
    else:
        total_lc_high = 0
        total_lc_low  = 0

        for name, entry in lc_entries:
            order  = entry.get("order", "?")
            result = entry.get("lc_result")
            spent  = entry.get("lc_spent")
            char_r = entry.get("char_result")
            floors = afford["floors"][name]

            if name == afford["pity_holder"]["lc"]:
                pity_str = f"pity: {global_lp}/80  {global_lg and 'GUARANTEED' or 'fresh'}"
            else:
                pity_str = "pity: 0/80  fresh"

            lc_label = display(name) + " LC"

            if result in ("won", "lost"):
                s = f"spent: {spent} SP" if spent else "spent: ?"
                lines.append(f"{order}. {lc_label:<18}  RESOLVED  ({s} -- 75/25: {result})")
                total_lc_high += spent or 0
                total_lc_low  += spent or 0
            elif result == "skip":
                lines.append(f"{order}. {lc_label:<18}  [ ] SKIPPED")
            elif char_r == "lost":
                lines.append(f"{order}. {lc_label:<18}  [-] BLOCKED  (lost char 50/50)")
            else:
                lines.append(f"{order}. {lc_label:<18}  high: {floors['lc_high']:>3} SP  low: {floors['lc_low']:>3} SP    [{pity_str}]")
                total_lc_high += floors["lc_high"]
                total_lc_low  += floors["lc_low"]

        lines.append("-" * 44)
        lines.append(f"   {'Total Required':<18}  high: {total_lc_high:>3} SP  low: {total_lc_low:>3} SP")

    lines.append("")

    # -------------------------
    # AFFORDABILITY  (Fribbels method)
    # -------------------------
    checkpoints = afford["checkpoints"]
    safe_at     = afford["safe_at"]
    width       = 29 + 9 * len(checkpoints)

    def pool_row(label, values):
        return f"  {label:<27}" + "".join(f"{v:>9}" for v in values)

    lines.append("// Affordability  (odds in the version you'll pull them, after earlier pulls)")
    lines.append(f"\\\\  50/50: {odds['char_win_rate']:g}%  LC: {odds['lc_win_rate']:g}%  "
                 f"Starlight: +{odds['starlight_refund']:g}%")
    lines.append("  " + fmt("SAFE", "Safe") + "             your win rate or better  "
                 f"(char {safe_at['char']:g}%, LC {safe_at['lc']:g}%)")
    lines.append("  " + fmt("CONDITIONAL", "Risky") + "            50% up to your win rate")
    lines.append("  " + fmt("BLOCKED", "Don't chance it") + "  under 50%")
    lines.append("-" * width)
    lines.append(pool_row("By end of", [label for label, _ in checkpoints]))
    lines.append(pool_row("SP available", [sp for _, sp in checkpoints]))
    lines.append("-" * width)

    for row in afford["rows"]:
        label = display(row["name"]) + (" (char)" if row["kind"] == "char" else " LC")
        cell  = " " + fmt(row["status"], f"{_pct(row['chance']):>4}")
        lines.append(f"  {label:<27}{' ' * (9 * row['column'])}{cell}")
    if not afford["rows"]:
        lines.append("  Nothing to pull for in these versions.")

    lines.append("-" * width)
    lines.append(pool_row("Remaining pool (average)", afford["left_low"]))
    lines.append(pool_row("Remaining pool (worst)",   afford["left_high"]))
    if afford["waiting"]:
        lines.append("")
        lines.append(f"  No version yet, not counted: {display_list(afford['waiting'])}")
    lines.append("")

    # -------------------------
    # RISK STATE
    # -------------------------
    lines.append("// Risk State")
    risk_label = "NO VERSIONS SET" if afford["risk"] == "UNDATED" else afford["risk"]
    lines.append(fmt(afford["risk"], risk_label))
    lines.append("")

    return "\n".join(lines)


register_view("dashboard", render_dashboard)
