"""Pure unit tests for the read-only insight views (flagpromote.insights).

No network: a FakeClient models the Flagsmith responses the views consume, so these
assert shaping, tag filtering, enabled-only filtering, stored-vs-simulated identity
selection, secret masking, and the empty-args guard directly.
"""
from __future__ import annotations

import types

import pytest

from flagpromote import insights
from flagpromote.insights import InsightError


class FakeClient:
    def __init__(self):
        self.s = types.SimpleNamespace(project_id=7)
        self.evaluate_calls: list[dict] = []

    def list_tags(self, project_id):
        return [{"id": 1, "label": "release-42"}, {"id": 2, "label": "kill-switch"}]

    def list_features(self, env_id):
        return [
            {"name": "checkout", "tags": [1], "num_segment_overrides": 2,
             "num_identity_overrides": 0,
             "environment_feature_state": {"enabled": True, "feature_state_value": "v2"}},
            {"name": "legacy", "tags": [2], "num_segment_overrides": 0,
             "num_identity_overrides": 1,
             "environment_feature_state": {"enabled": False, "feature_state_value": None}},
            {"name": "stripe_secret_key", "tags": [], "num_segment_overrides": 0,
             "num_identity_overrides": 0,
             "environment_feature_state": {"enabled": True,
                                           "feature_state_value": "sk_live_abcdefghij1234567890"}},
        ]

    def list_audit(self, environment_id=None, search=None, limit=20):
        return [
            {"created_date": "2026-11-28T10:00:00Z", "log": "Flag checkout enabled",
             "author": {"id": 3, "email": "mann@example.com"},
             "environment": {"name": "production"},
             "related_object_type": "FEATURE_STATE", "is_system_event": False},
            {"created_date": "2026-11-28T09:00:00Z", "log": "scheduled change",
             "author": None, "environment": None,
             "related_object_type": "FEATURE_STATE", "is_system_event": True},
        ][:limit]

    def list_identities(self, env_key, search=None, limit=50):
        return [{"id": 68, "identifier": "u0"}, {"id": 69, "identifier": "u1"}][:limit]

    def get_identity(self, env_key, identifier):
        return {"identifier": identifier,
                "traits": [{"trait_key": "plan", "trait_value": "free"}],
                "flags": [
                    {"feature": {"name": "checkout"}, "enabled": True,
                     "feature_state_value": "v2", "reason": "STATIC", "variant": None},
                    {"feature": {"name": "legacy"}, "enabled": False,
                     "feature_state_value": None, "reason": "STATIC", "variant": None},
                ]}

    def evaluate_identity(self, env_key, traits, identifier="flagpromote-sim", transient=True):
        self.evaluate_calls.append({"traits": traits, "identifier": identifier,
                                    "transient": transient})
        return {"identifier": identifier, "traits": traits,
                "flags": [{"feature": {"name": "checkout"}, "enabled": True,
                           "feature_state_value": "v2", "reason": "TARGETING_MATCH",
                           "variant": None}]}


def test_list_flags_shapes_and_sorts_enabled_first():
    rows = insights.list_flags(FakeClient(), env_id=2)
    assert [r["flag"] for r in rows] == ["checkout", "stripe_secret_key", "legacy"]
    checkout = rows[0]
    assert checkout["enabled"] is True and checkout["tags"] == ["release-42"]
    assert checkout["segment_overrides"] == 2 and checkout["identity_overrides"] == 0


def test_list_flags_tag_filter_by_label_and_id():
    assert [r["flag"] for r in insights.list_flags(FakeClient(), 2, tag="kill-switch")] == ["legacy"]
    assert [r["flag"] for r in insights.list_flags(FakeClient(), 2, tag="1")] == ["checkout"]


def test_list_flags_enabled_only():
    rows = insights.list_flags(FakeClient(), 2, enabled_only=True)
    assert all(r["enabled"] for r in rows)
    assert "legacy" not in {r["flag"] for r in rows}


def test_list_flags_masks_secret_value():
    rows = insights.list_flags(FakeClient(), 2)
    secret = next(r for r in rows if r["flag"] == "stripe_secret_key")
    assert secret["value"] != "sk_live_abcdefghij1234567890"
    assert "sensitive value" in secret["value"]


def test_activity_author_and_system_event():
    rows = insights.activity(FakeClient(), limit=5)
    assert rows[0]["author"] == "mann@example.com"
    assert rows[0]["environment"] == "production"
    assert rows[1]["author"] == "system" and rows[1]["system_event"] is True


def test_user_flags_stored_uses_saved_traits():
    out = insights.user_flags(FakeClient(), "envkey", identifier="u0")
    assert out["mode"] == "stored"
    assert out["traits"] == [{"trait_key": "plan", "trait_value": "free"}]
    assert {r["flag"] for r in out["flags"]} == {"checkout", "legacy"}


def test_user_flags_simulated_passes_traits_transient():
    c = FakeClient()
    out = insights.user_flags(c, "envkey", traits={"plan": "premium"}, enabled_only=True)
    assert out["mode"] == "simulated"
    assert c.evaluate_calls[0]["transient"] is True
    assert c.evaluate_calls[0]["traits"] == [{"trait_key": "plan", "trait_value": "premium"}]
    assert out["flags"][0]["reason"] == "TARGETING_MATCH"


def test_user_flags_requires_identifier_or_traits():
    with pytest.raises(InsightError):
        insights.user_flags(FakeClient(), "envkey")


def test_normalise_traits_accepts_dict_list_and_pairs():
    assert insights.normalise_traits({"a": 1}) == [{"trait_key": "a", "trait_value": 1}]
    assert insights.normalise_traits([["a", 1]]) == [{"trait_key": "a", "trait_value": 1}]
    assert insights.normalise_traits([{"trait_key": "a", "trait_value": 1}]) == \
        [{"trait_key": "a", "trait_value": 1}]
    with pytest.raises(InsightError):
        insights.normalise_traits(["bad"])


def test_list_users_shapes():
    assert insights.list_users(FakeClient(), "envkey", limit=1) == [{"identifier": "u0", "id": 68}]
