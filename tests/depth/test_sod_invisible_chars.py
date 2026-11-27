"""Delta-review (B): a requester whose name differs from an approver's only by an invisible
or combining codepoint must still be treated as the SAME person for separation of duties.
Allowlist matching stays exact (these spellings are not on it)."""
from __future__ import annotations

import pytest

from flagpromote.approval import ApprovalError, _canon_actor, approve, reject, withdraw
from flagpromote.store import Store

APV = ("siddhesh", "mann", "vedang")


@pytest.mark.parametrize("sneaky", [
    "siddhesh⠀",      # Braille blank (So)
    "siddㅤhesh",      # Hangul filler (Lo)
    "siddhesh́",      # combining acute (Mn)
    "siddheshﾠ",      # halfwidth Hangul filler
    "sid dhesh",      # no-break space
    "sid dhesh",      # em space (Zs)
])
def test_self_approval_via_invisible_or_combining_variant_is_refused(tmp_path, sneaky):
    s = Store(str(tmp_path / "x.db"))
    try:
        assert _canon_actor(sneaky) == "siddhesh"
        for verb in ("approve", "reject"):
            pid = s.create_plan(source_env_id=1, source_env_key="s", target_env_id=2, target_env_key="t",
                                plan_hash="h", reason="r", requester=sneaky, ttl_hours=24)
            with pytest.raises(ApprovalError, match="requester|editor"):
                if verb == "approve":
                    approve(s, pid, "siddhesh", approvers=APV)
                else:
                    reject(s, pid, "siddhesh", approvers=APV, reason="no")
            assert s.get_plan(pid)["state"] == "PLANNED"
    finally:
        s.close()


def test_distinct_people_stay_distinct():
    assert _canon_actor("mann") != _canon_actor("vedang")
    assert _canon_actor("Mann ") == "mann"
