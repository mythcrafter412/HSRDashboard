"""Schema 2 (v0.4.0): add the adjustable pull-odds settings to config."""

TARGET_VERSION = 2


def upgrade(state):
    # Values are written out here rather than imported, so this migration keeps
    # doing the same thing even if the app's defaults change later.
    odds = state.setdefault("config", {}).setdefault("odds", {})
    odds.setdefault("char_win_rate",    56.25)
    odds.setdefault("lc_win_rate",      78.125)
    odds.setdefault("starlight_refund", 7.5)
    return state
