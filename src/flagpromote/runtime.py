"""Shared entry point for the CLI and MCP server: open a client + store + env refs
from the environment, authenticated as the caller's own Flagsmith account. Keeps
credential loading and object wiring in one place."""
from __future__ import annotations

import contextlib
import dataclasses
from dataclasses import dataclass
from typing import Iterator

from .client import FlagsmithClient
from .config import Settings
from .identity import LOGIN_HINT, Identity, NotLoggedIn, is_org_api_key, IdentityError, load_token, resolve_identity
from .planner import EnvRef
from .store import Store


@dataclass
class Runtime:
    settings: Settings
    client: FlagsmithClient
    store: Store
    source: EnvRef
    target: EnvRef
    identity: Identity | None = None

    def who(self) -> Identity:
        """The calling Flagsmith account, resolved from the client's token on first use."""
        if self.identity is None:
            self.identity = resolve_identity(self.client)
        return self.identity


@contextlib.contextmanager
def open_runtime(settings: Settings | None = None) -> Iterator[Runtime]:
    """Without `settings`, authenticate with the caller's own token (FP_USER_TOKEN or the
    `fp login` credentials file) — never the bootstrap admin token in .env. With explicit
    `settings`, their `api_token` is the caller's token. Either way the caller is resolved
    through `/auth/users/me/` before anything else runs."""
    if settings is None:
        base = Settings.from_env()
        stored = load_token(base.api_url)
        if stored is None:
            raise NotLoggedIn(f"not logged in to Flagsmith at {base.api_url}; {LOGIN_HINT}")
        s = dataclasses.replace(base, api_token=stored.token)
    else:
        s = settings
        if not s.api_token or is_org_api_key(s.api_token):
            raise IdentityError(f"a personal Flagsmith token is required; {LOGIN_HINT}")
    client = FlagsmithClient(s, auth="token")
    store = None
    try:
        who = resolve_identity(client)
        store = Store(s.db_path)
        yield Runtime(settings=s, client=client, store=store,
                      source=EnvRef(key=s.source_env_key, id=s.source_env_id),
                      target=EnvRef(key=s.target_env_key, id=s.target_env_id),
                      identity=who)
    finally:
        if store is not None:
            store.close()
        client.close()
