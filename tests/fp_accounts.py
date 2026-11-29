"""Stable stand-in Flagsmith accounts for tests that need distinct principals without a server.

Production code only ever receives an `Identity` resolved from `/auth/users/me/`; tests that
exercise the engine (not identity resolution) build the same object directly. The user id is
derived from the name so `acct("mann")` is the same account everywhere in a run, and two names
are always two accounts.

Ported surface tests (the `*_acct.py` files) drive the CLI and MCP server the way the old
`--as NAME` / `requester=NAME` arguments did, but the name now selects which account the
runtime resolves (`Runtime.who()`), exactly as a different `fp login` would:

    pytestmark = pytest.mark.usefixtures("acct_runtime")
    acct_invoke(runner, cli.app, ["approve", pid, "--as", "siddhesh"])   # acts as acct("siddhesh")
    call("plan", mcp_args({"requester": "mann", "reason": "x"}))          # acts as acct("mann")

The permission side of the gate still runs for real against the live Flagsmith with the
test's (admin) token; distinct-user permission checks live in tests/auth.
"""
from __future__ import annotations

import contextlib
import zlib
from typing import Any, Sequence

import pytest

from flagpromote.identity import Identity
from flagpromote.runtime import Runtime

DOMAIN = "flagpromote.test"
_IDENTITY_OPTS = ("--as", "-r", "--requester")
_MCP_IDENTITY_KEYS = ("requester", "actor")
_current: list[Identity] = []


def acct(name: str) -> Identity:
    return Identity(user_id=1000 + zlib.crc32(name.encode()) % 1_000_000, email=f"{name}@{DOMAIN}")


def who(name: str) -> str:
    """The ledger label (`Identity.principal`) recorded for `acct(name)`."""
    return acct(name).principal


def current() -> Identity:
    return _current[-1] if _current else acct("operator")


def set_current(name: str | Identity) -> Identity:
    ident = name if isinstance(name, Identity) else acct(name)
    _current[:] = [ident]
    return ident


@contextlib.contextmanager
def acting_as(name: str):
    prev = list(_current)
    set_current(name)
    try:
        yield current()
    finally:
        _current[:] = prev


def strip_identity(args: Sequence[str]) -> list[str]:
    """Drop `--as NAME` / `-r NAME` / `--requester NAME` (selecting acct(NAME) instead).
    `fp ledger --requester/--actor` are email search filters and are left alone."""
    if list(args[:1]) == ["ledger"]:
        return list(args)
    out: list[str] = []
    it = iter(list(args))
    for a in it:
        if a in _IDENTITY_OPTS:
            set_current(next(it))
        elif any(a.startswith(o + "=") for o in _IDENTITY_OPTS):
            set_current(a.split("=", 1)[1])
        else:
            out.append(a)
    return out


def acct_invoke(runner, app, args: Sequence[str], **kw: Any):
    return runner.invoke(app, strip_identity(args), **kw)


def mcp_args(args: dict | None) -> dict:
    """Pop the removed free-text identity keys, selecting acct(value) instead."""
    d = dict(args or {})
    for k in _MCP_IDENTITY_KEYS:
        if k in d:
            set_current(str(d.pop(k)))
    return d


@pytest.fixture
def acct_runtime(monkeypatch):
    """Every Runtime in the test resolves to the currently selected stand-in account."""
    _current.clear()
    monkeypatch.setattr(Runtime, "who", lambda self: current())
    yield
    _current.clear()
