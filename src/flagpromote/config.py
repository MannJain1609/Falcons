"""Configuration for Flag Promote: loads the git-ignored .env and exposes settings.

No secrets are logged. The .env is parsed by hand (no python-dotenv dependency).
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ENV = REPO_ROOT / ".env"


def load_env(path: Path | str | None = None) -> dict[str, str]:
    """Parse a .env file into a dict. Missing file => empty dict."""
    p = Path(path) if path else DEFAULT_ENV
    out: dict[str, str] = {}
    if not p.exists():
        return out
    for line in p.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k.strip()] = v.strip()
    return out


def _origin(src: str, name: str) -> str:
    return f"env var {name}" if src == "env var" else src


@dataclass(frozen=True)
class Settings:
    api_url: str
    api_token: str
    master_api_key: str
    project_id: int
    source_env_key: str
    source_env_id: int
    target_env_key: str
    target_env_id: int
    # Demo approver allowlist (CONTEXT.md pre-approved decision).
    approvers: tuple[str, ...] = ("siddhesh", "mann", "vedang")
    # Per-target-env allowlists (flow 6); falls back to `approvers` when an env is absent.
    env_approvers: dict[int, tuple[str, ...]] = field(default_factory=dict)
    db_path: str = str(REPO_ROOT / "flagpromote.db")
    plan_ttl_hours: int = 24
    batch_cap: int = 50
    # a lock whose heartbeat is younger than this is "fresh" and needs --force to break (flow 27)
    lock_stale_seconds: int = 60
    # provenance of each resolved key: "env var" | ".env" | "default" | "explicit settings"
    sources: dict[str, str] = field(default_factory=dict, compare=False)
    # keys where a process env var replaced a DIFFERENT value present in .env (silent-redirect guard)
    overridden: dict[str, str] = field(default_factory=dict, compare=False)

    def approvers_for(self, target_env_id: int) -> tuple[str, ...]:
        """Approver allowlist scoped to a target environment (flow 6)."""
        return self.env_approvers.get(target_env_id, self.approvers)

    def environment_banner(self) -> str:
        """One line naming the resolved source/target environments and where each value came
        from, so an exported env var that redirects a promotion can never be silent."""
        def part(role: str, key_name: str, id_name: str, key: str, eid: int) -> str:
            src = lambda n: self.sources.get(n, "unknown source")
            txt = (f"{role} environment {key or '(unset)'} (id {eid}) "
                   f"[key from {_origin(src(key_name), key_name)}; id from {_origin(src(id_name), id_name)}]")
            for n in (key_name, id_name):
                if n in self.overridden:
                    txt += f" -- {n} from the environment OVERRIDES .env value {self.overridden[n]!r}"
            return txt
        return ("Flag Promote: " + part("source", "SOURCE_ENV_KEY", "SOURCE_ENV_ID", self.source_env_key, self.source_env_id)
                + " -> " + part("TARGET", "TARGET_ENV_KEY", "TARGET_ENV_ID", self.target_env_key, self.target_env_id))

    @staticmethod
    def from_env(env: dict[str, str] | None = None) -> "Settings":
        sources: dict[str, str] = {}
        overridden: dict[str, str] = {}
        if env is not None:
            e = env
            sources = {k: "explicit settings" for k in e}
        else:
            file_env = load_env()
            e = {**file_env, **os.environ}
            for k in e:
                sources[k] = "env var" if k in os.environ else ".env"
                if k in os.environ and k in file_env and file_env[k] != os.environ[k]:
                    overridden[k] = file_env[k]

        def _int(key: str, default: int = 0) -> int:
            try:
                return int(e.get(key, default))
            except (TypeError, ValueError):
                return default

        return Settings(
            api_url=e.get("FLAGSMITH_API_URL", "http://localhost:8000/api/v1").rstrip("/"),
            api_token=e.get("FLAGSMITH_API_TOKEN", ""),
            master_api_key=e.get("FLAGSMITH_MASTER_API_KEY", ""),
            project_id=_int("FLAGSMITH_PROJECT_ID"),
            source_env_key=e.get("SOURCE_ENV_KEY", ""),
            source_env_id=_int("SOURCE_ENV_ID"),
            target_env_key=e.get("TARGET_ENV_KEY", ""),
            target_env_id=_int("TARGET_ENV_ID"),
            db_path=e.get("FLAGPROMOTE_DB_PATH") or str(REPO_ROOT / "flagpromote.db"),
            sources=sources, overridden=overridden,
        )
