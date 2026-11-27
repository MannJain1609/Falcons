"""Review item 5b: apply._norm_cfg must not swallow segment-read errors (which silently
disabled pipeline-override stripping and could VOID a plan on a transient blip)."""
from __future__ import annotations

import httpx
import pytest

from flagpromote import apply as apply_mod
from flagpromote.client import FlagsmithError
from flagpromote.models import FlagConfig, SegmentOverride


class _Boom:
    def __init__(self, exc):
        self.exc = exc

    def list_segments(self):
        raise self.exc


def _cfg():
    return FlagConfig(feature_id=1, feature_name="f", enabled=True, value="v",
                      segment_overrides=(SegmentOverride(segment_id=5, priority=1, enabled=True,
                                                         value=None),))


@pytest.mark.parametrize("exc", [httpx.ConnectError("down"), FlagsmithError(500, "boom", "GET", "segments")])
def test_segment_read_failure_is_surfaced_not_swallowed(exc):
    with pytest.raises(type(exc)):
        apply_mod._norm_cfg(_Boom(exc), {}, _cfg(), is_undo=False)


def test_undo_and_override_free_configs_do_not_read_segments():
    boom = _Boom(RuntimeError("must not be called"))
    apply_mod._norm_cfg(boom, {}, _cfg(), is_undo=True)
    apply_mod._norm_cfg(boom, {}, FlagConfig(feature_id=1, feature_name="f", enabled=True, value="v"),
                        is_undo=False)
