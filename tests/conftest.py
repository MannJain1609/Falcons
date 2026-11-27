"""Test fixtures.

Pure tests need nothing here. Live tests use a `world` fixture that builds a throwaway
Flagsmith project with its own source/target environments, seeds flags, and tears the
project down afterwards — so every live test starts from a known, isolated state against
the real local OSS Flagsmith verified in Phase 0.
"""
from __future__ import annotations

import dataclasses
import uuid
from typing import Any

import httpx
import pytest

from flagpromote.client import FlagsmithClient
from flagpromote.config import Settings, load_env
from flagpromote.planner import EnvRef
from flagpromote.store import Store


def _reachable(url: str) -> bool:
    try:
        return httpx.get(url, timeout=3.0).status_code < 500
    except Exception:
        return False


@pytest.fixture(scope="session")
def base_settings() -> Settings:
    return Settings.from_env()


@pytest.fixture(scope="session")
def org_id() -> int:
    return int(load_env().get("FLAGSMITH_ORG_ID", "1"))


@pytest.fixture(scope="session")
def _live(base_settings: Settings) -> bool:
    if not base_settings.api_token:
        pytest.skip("no FLAGSMITH_API_TOKEN; live tests skipped")
    if not _reachable(base_settings.api_url + "/"):
        pytest.skip(f"Flagsmith not reachable at {base_settings.api_url}; live tests skipped")
    return True


@dataclasses.dataclass
class Seeded:
    name: str
    id: int


@dataclasses.dataclass
class World:
    """A live test sandbox over the real project + source/target envs. Every feature and
    segment it creates is name-spaced with a per-test id and deleted on teardown, so tests
    stay isolated from each other and from the demo data without needing project-create."""
    client: FlagsmithClient
    project_id: int
    source: EnvRef
    target: EnvRef
    uid: str
    _features: list[int] = dataclasses.field(default_factory=list)
    _segments: list[int] = dataclasses.field(default_factory=list)
    _tags: dict = dataclasses.field(default_factory=dict)

    def ns(self, name: str) -> str:
        return f"fp_{self.uid}_{name}"

    def seed(self, name: str, *, source: dict[str, Any] | None = None,
             target: dict[str, Any] | None = None, mv_options: list[dict] | None = None,
             tags: list[int] | None = None) -> Seeded:
        feat = self.client.create_feature(self.project_id, self.ns(name),
                                          mv_options=mv_options, tags=tags)
        fid = feat["id"]
        self._features.append(fid)
        if source is not None:
            self.set(self.source.key, fid, **source)
        if target is not None:
            self.set(self.target.key, fid, **target)
        return Seeded(name=feat["name"], id=fid)

    def set(self, env_key: str, fid: int, *, enabled: bool = False,
            value: Any = None, vtype: str = "string", overrides: list[dict] | None = None) -> None:
        ed: dict[str, Any] = {"enabled": enabled}
        ed["value"] = None if value is None else {"type": vtype, "value": value}
        body: dict[str, Any] = {"environment_default": ed}
        if overrides is not None:
            body["segment_overrides"] = overrides
        self.client.patch_flag(env_key, fid, body)

    def segment(self, name: str, rules: list[dict] | None = None, feature: int | None = None,
                raw: bool = False) -> int:
        # raw=True keeps the name verbatim (e.g. a "pipeline:" prefix the planner keys on)
        seg_name = name if raw else self.ns(name)
        seg = self.client.create_segment(self.project_id, seg_name, rules=rules, feature=feature)
        self._segments.append(seg["id"])
        return seg["id"]

    def mismatch_mv_options(self, monkeypatch) -> None:
        """Seed helper (flow 4): Flagsmith shares MV options per feature, so a real
        option-set mismatch cannot be created through the API. Make the planner's raw
        TARGET read report a disjoint option set instead."""
        real = self.client.get_flag_raw
        target_key = self.target.key

        def fake(env_key, fid, **kw):
            body = real(env_key, fid, **kw)
            if env_key == target_key:
                body = dict(body)
                ed = dict(body.get("environment_default") or {})
                ed["variants"] = [{"id": 999001, "weight": 50.0}, {"id": 999002, "weight": 50.0}]
                body["environment_default"] = ed
            return body

        monkeypatch.setattr(self.client, "get_flag_raw", fake)

    def tag(self, label: str) -> int:
        """Create (once per World) a project tag with the given exact label; return its id."""
        if label not in self._tags:
            t = self.client.create_tag(self.project_id, label)
            self._tags[label] = t["id"]
        return self._tags[label]

    def cleanup(self) -> None:
        for fid in self._features:
            try:
                self.client.api("DELETE", f"/projects/{self.project_id}/features/{fid}/")
            except Exception:
                pass
        for sid in self._segments:
            try:
                self.client.api("DELETE", f"/projects/{self.project_id}/segments/{sid}/")
            except Exception:
                pass
        for tid in self._tags.values():
            try:
                self.client.api("DELETE", f"/projects/{self.project_id}/tags/{tid}/")
            except Exception:
                pass


@pytest.fixture
def world(_live, base_settings: Settings):
    client = FlagsmithClient(base_settings, auth="token")
    w = World(client=client, project_id=base_settings.project_id,
              source=EnvRef(key=base_settings.source_env_key, id=base_settings.source_env_id),
              target=EnvRef(key=base_settings.target_env_key, id=base_settings.target_env_id),
              uid=uuid.uuid4().hex[:8])
    try:
        yield w
    finally:
        w.cleanup()
        client.close()


@pytest.fixture
def store(tmp_path):
    s = Store(str(tmp_path / "test.db"))
    try:
        yield s
    finally:
        s.close()


@pytest.fixture
def cli_env(world, tmp_path, monkeypatch):
    """Drive the Typer CLI against live Flagsmith with a shared store, as separate
    process invocations would via the db file. Yields (world, runtime)."""
    import contextlib

    from flagpromote import cli
    from flagpromote.runtime import Runtime

    store = Store(str(tmp_path / "cli.db"))
    rt = Runtime(settings=world.client.s, client=world.client, store=store,
                 source=world.source, target=world.target)

    @contextlib.contextmanager
    def fake_open_runtime(settings=None):
        yield rt

    monkeypatch.setattr(cli, "open_runtime", fake_open_runtime)
    try:
        yield world, rt
    finally:
        store.close()
