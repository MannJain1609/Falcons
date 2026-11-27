"""Regression (T3c canary scan): a token-shaped secret in a neutral-named flag's DEFAULT
value was printed in clear by diff/plan (CLI, --json, MCP) and by the undo diff's `before`.
Root cause render.py aspect_to_dict: the heuristic ran on the rendered repr
"string:'...'" (never matches the token regex) and only on `after`. Flagsmith-free."""
import json

from test_depth_t3_surfaces import SHAPED_SECRET, _surfaces, canary_world  # noqa: F401


def test_token_shaped_value_masked_even_with_neutral_flag_name(canary_world):
    """flow 33: 'secret-looking' values are masked everywhere — including the flag's
    default value, not only inside segment overrides."""
    fs, db, _ = canary_world
    out = _surfaces(fs, db)
    assert [k for k, v in out.items() if SHAPED_SECRET in v] == []


