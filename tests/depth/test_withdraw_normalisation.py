"""Review item 5a: `withdraw` must canonicalise names exactly like approve/reject
(NFKC + strip + casefold + control/format-char removal), not compare raw strings."""
from __future__ import annotations

import pytest

from flagpromote.approval import ApprovalError, withdraw
from flagpromote.planner import build_plan


@pytest.mark.parametrize("variant", ["MANN", "  mann\t", "Ｍａｎｎ", "ma​nn", "Mann\n"])
def test_withdraw_accepts_same_person_in_any_spelling(world, store, variant):
    f = world.seed("wd_norm", source={"enabled": True, "value": "b"},
                   target={"enabled": False, "value": "a"})
    p = build_plan(world.client, store, source=world.source, target=world.target,
                   requester="mann", reason="r", feature_names=[f.name])
    d = withdraw(store, p.plan_id, variant)
    assert d.state == "WITHDRAWN"


def test_withdraw_still_refuses_a_different_person(world, store):
    f = world.seed("wd_norm_other", source={"enabled": True, "value": "b"},
                   target={"enabled": False, "value": "a"})
    p = build_plan(world.client, store, source=world.source, target=world.target,
                   requester="mann", reason="r", feature_names=[f.name])
    for who in ("manna", "vedang", "", "m ann"):
        with pytest.raises(ApprovalError, match="only the requester"):
            withdraw(store, p.plan_id, who)
    assert store.get_plan(p.plan_id)["state"] == "PLANNED"
