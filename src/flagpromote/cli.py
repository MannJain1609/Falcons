"""Flag Promote CLI (skeleton).

Phase 0 placeholder so the `flagpromote` / `fp` entry points resolve. Real verbs
(diff, plan, approve, apply, verify, undo, ledger) are added in later phases.
"""
from __future__ import annotations

import typer

from flagpromote import __version__

app = typer.Typer(help="Flag Promote — promote Flagsmith flags like code ships.", no_args_is_help=True)


@app.callback()
def _root() -> None:
    """Flag Promote: plan, approve, apply, verify, undo Flagsmith promotions."""


@app.command()
def version() -> None:
    """Print the Flag Promote version."""
    typer.echo(f"flagpromote {__version__}")


if __name__ == "__main__":
    app()
