"""Shared entry point for the CLI and MCP server: open a client + store + env refs
from the environment. Keeps credential loading and object wiring in one place."""
from __future__ import annotations

import contextlib
from dataclasses import dataclass
from typing import Iterator

from .client import FlagsmithClient
from .config import Settings
from .planner import EnvRef
from .store import Store


@dataclass
class Runtime:
    settings: Settings
    client: FlagsmithClient
    store: Store
    source: EnvRef
    target: EnvRef


@contextlib.contextmanager
def open_runtime(settings: Settings | None = None) -> Iterator[Runtime]:
    s = settings or Settings.from_env()
    client = FlagsmithClient(s, auth="token")
    store = Store(s.db_path)
    rt = Runtime(
        settings=s, client=client, store=store,
        source=EnvRef(key=s.source_env_key, id=s.source_env_id),
        target=EnvRef(key=s.target_env_key, id=s.target_env_id))
    try:
        yield rt
    finally:
        store.close()
        client.close()
