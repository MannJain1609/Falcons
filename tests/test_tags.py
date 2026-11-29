"""Pure unit tests for the tag-management core (flagpromote.tags).

No network: a FakeClient models Flagsmith's project tags + feature tag-lists in memory,
so these assert the guard logic, label/id resolution, and idempotency directly.
"""
from __future__ import annotations

import types

import pytest

from flagpromote import tags as T
from flagpromote.tags import TagError


class FakeClient:
    def __init__(self):
        self.s = types.SimpleNamespace(project_id=7)
        self._tags: list[dict] = []
        self._features: list[dict] = []
        self._next = 100

    # tag store
    def list_tags(self, project_id):
        return [dict(t) for t in self._tags]

    def create_tag(self, project_id, label, color="#3d4db6", description=None):
        self._next += 1
        t = {"id": self._next, "label": label, "color": color, "description": description}
        self._tags.append(t)
        return dict(t)

    def update_tag(self, project_id, tag_id, fields):
        for t in self._tags:
            if t["id"] == tag_id:
                t.update(fields)
                return dict(t)
        raise AssertionError("no such tag")

    def delete_tag(self, project_id, tag_id):
        self._tags = [t for t in self._tags if t["id"] != tag_id]

    # feature store
    def add_feature(self, name, tags=None):
        self._next += 1
        f = {"id": self._next, "name": name, "tags": list(tags or [])}
        self._features.append(f)
        return f

    def list_project_features(self):
        return [dict(f) for f in self._features]

    def set_feature_tags(self, project_id, feature_id, tag_ids):
        for f in self._features:
            if f["id"] == feature_id:
                f["tags"] = list(tag_ids)
                return dict(f)
        raise AssertionError("no such feature")


@pytest.fixture
def c():
    return FakeClient()


def test_create_rejects_blank_and_duplicate(c):
    T.create_tag(c, "release-42")
    with pytest.raises(TagError, match="already exists"):
        T.create_tag(c, "release-42")
    with pytest.raises(TagError, match="non-empty"):
        T.create_tag(c, "   ")


def test_resolve_by_label_and_id(c):
    t = T.create_tag(c, "qa")
    assert T.resolve_tag(c, "qa")["id"] == t["id"]
    assert T.resolve_tag(c, str(t["id"]))["label"] == "qa"
    with pytest.raises(TagError, match="no tag labelled"):
        T.resolve_tag(c, "missing")


def test_list_reports_usage_and_governance(c):
    kid = T.create_tag(c, "do-not-promote")["id"]
    T.create_tag(c, "release-42")
    c.add_feature("payouts", tags=[kid])
    rows = {r["label"]: r for r in T.list_tags(c)}
    assert rows["do-not-promote"]["governance"] is True
    assert rows["do-not-promote"]["flag_count"] == 1
    assert rows["do-not-promote"]["flags"] == ["payouts"]
    assert rows["release-42"]["governance"] is False
    assert rows["release-42"]["flag_count"] == 0


def test_delete_plain_unused_tag_is_allowed(c):
    T.create_tag(c, "release-42")
    res = T.delete_tag(c, "release-42")
    assert res["deleted"] is True
    assert c.list_tags(7) == []


def test_delete_governance_tag_requires_confirm(c):
    T.create_tag(c, "do-not-promote")
    with pytest.raises(TagError) as ei:
        T.delete_tag(c, "do-not-promote")
    token = ei.value.args[0].split("confirm='")[1].rstrip("'.")
    # still present after refusal
    assert len(c.list_tags(7)) == 1
    res = T.delete_tag(c, "do-not-promote", confirm=token)
    assert res["was_governance"] is True
    assert c.list_tags(7) == []


def test_delete_in_use_tag_requires_confirm_and_reports_flags(c):
    tid = T.create_tag(c, "beta")["id"]
    c.add_feature("checkout", tags=[tid])
    with pytest.raises(TagError, match="attached to 1 flag"):
        T.delete_tag(c, "beta")


def test_relabel_to_governance_is_guarded(c):
    T.create_tag(c, "wip")
    with pytest.raises(TagError, match="governance tag"):
        T.update_tag(c, "wip", label="do-not-promote")


def test_update_color_only_is_unguarded(c):
    T.create_tag(c, "release-42")
    out = T.update_tag(c, "release-42", color="#ff0000")
    assert out["color"] == "#ff0000"


def test_tag_flag_is_additive_and_idempotent(c):
    T.create_tag(c, "release-42")
    f = c.add_feature("checkout")
    r1 = T.tag_flag(c, "checkout", ["release-42"])
    assert r1["changed"] is True and r1["after"] == ["release-42"]
    r2 = T.tag_flag(c, "checkout", ["release-42"])
    assert r2["changed"] is False
    # tag can also be given by id, and flag by id
    T.create_tag(c, "qa")
    qid = T.resolve_tag(c, "qa")["id"]
    r3 = T.tag_flag(c, f["id"], [str(qid)])
    assert set(r3["after"]) == {"release-42", "qa"}


def test_untag_flag_removes_only_requested(c):
    a = T.create_tag(c, "release-42")["id"]
    b = T.create_tag(c, "qa")["id"]
    c.add_feature("checkout", tags=[a, b])
    r = T.untag_flag(c, "checkout", ["qa"])
    assert r["after"] == ["release-42"]
    # idempotent
    r2 = T.untag_flag(c, "checkout", ["qa"])
    assert r2["changed"] is False


def test_tag_flag_unknown_tag_fails_closed(c):
    c.add_feature("checkout")
    with pytest.raises(TagError, match="no tag labelled"):
        T.tag_flag(c, "checkout", ["ghost"])
