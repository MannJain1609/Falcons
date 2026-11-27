"""In-memory stand-in for `FlagsmithClient` used by the Flagsmith-free depth tests.

It models exactly the surface the planner / apply / undo / verify code calls, with the
write semantics verified live in Phase 0 (S-D): `__future__` PATCH replaces the
environment default and *merges* segment overrides by segment id; PUT replaces the whole
flag. It keeps its own write log so tests can assert what was (not) written without going
through Flag Promote's read path. Not a mock of behaviour we want to test — a world model.
"""
from __future__ import annotations

import contextlib
import copy
import dataclasses
from typing import Any

from flagpromote.client import EnvInfo, FlagsmithError
from flagpromote.config import Settings
from flagpromote.models import FlagConfig
from flagpromote.planner import EnvRef
from flagpromote.runtime import Runtime
from flagpromote.store import Store

SRC_KEY, TGT_KEY = "SRCKEY", "TGTKEY"
SRC_ID, TGT_ID = 101, 202


def fake_settings(db_path: str = ":memory:", **kw) -> Settings:
    base = dict(api_url="http://fake.invalid/api/v1", api_token="FAKE-TOKEN-NOT-SECRET",
                master_api_key="", project_id=1, source_env_key=SRC_KEY, source_env_id=SRC_ID,
                target_env_key=TGT_KEY, target_env_id=TGT_ID, db_path=db_path)
    base.update(kw)
    return Settings(**base)


def body(enabled: bool = False, value: Any = None, vtype: str = "string",
         overrides: list[dict] | None = None, variants: list[dict] | None = None) -> dict:
    ed: dict[str, Any] = {"enabled": enabled,
                          "value": None if value is None else {"type": vtype, "value": value}}
    if variants:
        ed["variants"] = variants
    return {"environment_default": ed, "segment_overrides": list(overrides or [])}


def override(seg_id: int, priority: int, enabled: bool, value: Any = None,
             vtype: str = "string") -> dict:
    return {"segment": {"id": seg_id}, "priority": priority, "enabled": enabled,
            "value": None if value is None else {"type": vtype, "value": value}}


class FakeFlagsmith:
    def __init__(self, settings: Settings | None = None):
        self.s = settings or fake_settings()
        self.env_ids = {SRC_KEY: SRC_ID, TGT_KEY: TGT_ID}
        self.features: dict[int, dict] = {}          # fid -> {"name", "tags": [tid]}
        self.state: dict[str, dict[int, dict]] = {SRC_KEY: {}, TGT_KEY: {}}
        self.segments: dict[int, dict] = {}
        self.tags: dict[int, str] = {}
        self.min_cr: dict[str, int | None] = {SRC_KEY: None, TGT_KEY: None}
        self.writes: list[tuple[str, str, int, dict]] = []   # (method, env, fid, body)
        self.fail_write_fids: set[int] = set()
        self._next = 1

    # -- seeding -------------------------------------------------------------
    def _id(self) -> int:
        self._next += 1
        return self._next

    def add_feature(self, name: str, *, source: dict | None = None, target: dict | None = None,
                    tags: tuple[str, ...] = ()) -> int:
        fid = self._id()
        tids = [self.tag(t) for t in tags]
        self.features[fid] = {"name": name, "tags": tids}
        self.state[SRC_KEY][fid] = copy.deepcopy(source or body())
        self.state[TGT_KEY][fid] = copy.deepcopy(target or body())
        return fid

    def add_segment(self, name: str, trait: tuple[str, str] = ("plan", "premium")) -> int:
        sid = self._id()
        self.segments[sid] = {"id": sid, "name": name, "rules": [{"type": "ALL", "rules": [], "conditions": [
            {"operator": "EQUAL", "property": trait[0], "value": trait[1]}]}]}
        return sid

    def tag(self, label: str) -> int:
        for tid, lab in self.tags.items():
            if lab == label:
                return tid
        tid = self._id()
        self.tags[tid] = label
        return tid

    # -- client surface ------------------------------------------------------
    def close(self) -> None:
        pass

    def list_features(self, env_id: int) -> list[dict]:
        return [{"id": fid, "name": f["name"], "tags": list(f["tags"])}
                for fid, f in self.features.items()]

    def list_segments(self, include_feature_specific: bool = True) -> list[dict]:
        return [copy.deepcopy(s) for s in self.segments.values()]

    def get_environment(self, env_key: str) -> EnvInfo:
        return EnvInfo(api_key=env_key, id=self.env_ids[env_key], name=env_key,
                       minimum_change_request_approvals=self.min_cr.get(env_key),
                       use_v2_feature_versioning=False)

    def api(self, method: str, path: str, **kw: Any) -> Any:
        if method == "GET" and path.endswith("/tags/"):
            return {"results": [{"id": t, "label": l} for t, l in self.tags.items()]}
        raise FlagsmithError(404, {"detail": "fake: unsupported"}, method, path)

    def feature_state_meta(self, env_key: str, feature_id: int) -> dict:
        return {}

    def get_flag_raw(self, env_key: str, feature_id: int, **kw: Any) -> dict:
        if feature_id not in self.state[env_key]:
            raise FlagsmithError(404, {"detail": "Not found."}, "GET", f"{env_key}/{feature_id}")
        return copy.deepcopy(self.state[env_key][feature_id])

    def get_flag(self, env_key: str, feature_id: int, feature_name: str, **kw: Any) -> FlagConfig:
        return FlagConfig.from_future(feature_id, feature_name, self.get_flag_raw(env_key, feature_id))

    def _check_write(self, method: str, env_key: str, fid: int) -> None:
        if fid in self.fail_write_fids:
            raise FlagsmithError(500, {"detail": "fake injected failure"}, method, f"{env_key}/{fid}")

    def patch_flag(self, env_key: str, feature_id: int, b: dict, **kw: Any) -> dict:
        self._check_write("PATCH", env_key, feature_id)
        self.writes.append(("PATCH", env_key, feature_id, copy.deepcopy(b)))
        cur = self.state[env_key].setdefault(feature_id, body())
        if "environment_default" in b:
            ed = dict(b["environment_default"])
            ed.setdefault("value", None)
            cur["environment_default"] = ed
        if "segment_overrides" in b:
            by_seg = {o["segment"]["id"]: o for o in cur.get("segment_overrides", [])}
            for o in b["segment_overrides"]:
                by_seg[o["segment"]["id"]] = copy.deepcopy(o)
            cur["segment_overrides"] = list(by_seg.values())
        return {}

    def put_flag(self, env_key: str, feature_id: int, b: dict, **kw: Any) -> dict:
        self._check_write("PUT", env_key, feature_id)
        self.writes.append(("PUT", env_key, feature_id, copy.deepcopy(b)))
        new = copy.deepcopy(b)
        new.setdefault("segment_overrides", [])
        self.state[env_key][feature_id] = new
        return {}

    def evaluate_transient(self, env_key: str, traits: list[dict], identifier: str = "x") -> list[dict]:
        tmap = {t["trait_key"]: t["trait_value"] for t in traits}
        out = []
        for fid, f in self.features.items():
            raw = self.state[env_key].get(fid)
            if raw is None:
                continue
            enabled = raw["environment_default"]["enabled"]
            val = (raw["environment_default"].get("value") or {}).get("value")
            for o in sorted(raw.get("segment_overrides", []), key=lambda o: o["priority"]):
                seg = self.segments.get(o["segment"]["id"])
                conds = [c for r in (seg or {}).get("rules", []) for c in r.get("conditions", [])]
                if conds and all(tmap.get(c["property"]) == c["value"] for c in conds):
                    enabled = o["enabled"]
                    val = (o.get("value") or {}).get("value")
                    break
            out.append({"feature": {"id": fid, "name": f["name"]}, "enabled": enabled,
                        "feature_state_value": val})
        return out

    # -- convenience -----------------------------------------------------------
    def runtime(self, store: Store) -> Runtime:
        return Runtime(settings=self.s, client=self, store=store,
                       source=EnvRef(key=SRC_KEY, id=SRC_ID), target=EnvRef(key=TGT_KEY, id=TGT_ID))

    def patch_open_runtime(self, monkeypatch, module, db_path: str) -> None:
        """Point `module.open_runtime` (cli or server) at this fake with a fresh Store per
        call on `db_path` — as separate CLI invocations / MCP worker threads would."""
        fake = self

        @contextlib.contextmanager
        def _open(settings=None):
            st = Store(db_path)
            try:
                yield fake.runtime(st)
            finally:
                st.close()

        monkeypatch.setattr(module, "open_runtime", _open)
