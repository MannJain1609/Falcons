#!/usr/bin/env python3
"""T9: Coverage-guided libFuzzer (Atheris) harness for Flag Promote parsers,
normalisers, hash canonicaliser, renderer, and stored plan-JSON loading.

Run via:
    uv run --with atheris python scripts/fuzz_parsers_atheris.py -atheris_runs=50000
"""
from __future__ import annotations

import json
import math
import sys
import tempfile
from pathlib import Path
from typing import Any

import atheris

with atheris.instrument_imports():
    from flagpromote import approval, hashing, models, render
    from flagpromote.diff import diff_flag
    from flagpromote.store import Store


def _seed_corpus(corpus_dir: Path) -> None:
    corpus_dir.mkdir(parents=True, exist_ok=True)
    samples = [
        b'{"environment_default":{"enabled":true,"value":{"type":"string","value":"v2"},"variants":[]},"segment_overrides":[{"segment":{"id":1},"priority":1,"enabled":true,"value":{"type":"integer","value":"42"}}]}',
        b'{"environment_default":{"enabled":false,"value":null,"variants":[{"id":1,"weight":50.0},{"id":2,"weight":50.0}]},"segment_overrides":[]}',
        b'{"environment_default":null,"segment_overrides":null}',
        b'{"environment_default":{"enabled":true,"value":{"type":"boolean","value":"true"},"variants":null},"segment_overrides":[{"segment":{"id":1},"priority":null,"enabled":false,"value":null,"variants":null}]}',
        b'string:\'sk_live_canary1234567890abcdef; hello\'',
        b'{"after_json":"{bad","snapshots_json":"{}"}',
    ]
    for i, b in enumerate(samples):
        (corpus_dir / f"seed_{i}").write_bytes(b)


def _fuzz_value_dict(fdp: atheris.FuzzedDataProvider) -> dict[str, Any] | None:
    if fdp.ConsumeBool():
        return None
    vtype_choice = fdp.ConsumeIntInRange(0, 4)
    vtype = [None, "string", "integer", "boolean", fdp.ConsumeUnicodeNoSurrogates(10)][vtype_choice]
    val = None if fdp.ConsumeBool() else fdp.ConsumeUnicodeNoSurrogates(60)
    return {"type": vtype, "value": val}


def _fuzz_future_dict(fdp: atheris.FuzzedDataProvider) -> dict[str, Any]:
    ed: dict[str, Any] | None
    if fdp.ConsumeIntInRange(0, 9) == 0:
        ed = None
    else:
        n_var = fdp.ConsumeIntInRange(0, 3)
        variants: list[dict[str, Any]] | None
        if fdp.ConsumeIntInRange(0, 9) == 0:
            variants = None
        else:
            variants = []
            for idx in range(n_var):
                w = fdp.PickValueInList([0.0, -0.0, 25.5, 50.0, 100.0]) if fdp.ConsumeBool() else round(abs(fdp.ConsumeFloatInRange(0.0, 100.0)), 4)
                variants.append({"id": idx + 1, "weight": w})
        ed = {
            "enabled": fdp.ConsumeBool(),
            "value": _fuzz_value_dict(fdp),
            "variants": variants,
        }
    segs: list[dict[str, Any]] | None
    if fdp.ConsumeIntInRange(0, 9) == 0:
        segs = None
    else:
        segs = []
        used = set()
        for _ in range(fdp.ConsumeIntInRange(0, 4)):
            sid = fdp.ConsumeIntInRange(1, 20)
            if sid in used:
                continue
            used.add(sid)
            prio = None if fdp.ConsumeIntInRange(0, 9) == 0 else fdp.ConsumeIntInRange(0, 10)
            ov_vars = None if fdp.ConsumeIntInRange(0, 9) == 0 else []
            segs.append({
                "segment": {"id": sid},
                "priority": prio,
                "enabled": fdp.ConsumeBool(),
                "value": _fuzz_value_dict(fdp),
                "variants": ov_vars,
            })
    return {"environment_default": ed, "segment_overrides": segs}


def TestOneInput(data: bytes) -> None:
    fdp = atheris.FuzzedDataProvider(data)
    mode = fdp.ConsumeIntInRange(0, 3)

    if mode == 0:
        # Structured Flagsmith __future__ dict fuzzing (no swallowing TypeError/KeyError on valid shapes!)
        src_raw = _fuzz_future_dict(fdp)
        tgt_raw = _fuzz_future_dict(fdp)
        src = models.FlagConfig.from_future(1, "fuzz_flag", src_raw)
        tgt = models.FlagConfig.from_future(1, "fuzz_flag", tgt_raw)
        d = diff_flag(src, tgt, prune=fdp.ConsumeBool())
        h1 = hashing.flag_hash(src)
        h2 = hashing.flag_hash(models.FlagConfig.from_future(1, "fuzz_flag", src.to_future_body(replace=True)))
        assert h1 == h2, f"round-trip hash drift: {src!r}"
        _ = hashing.plan_hash([(src, tgt)])
        _ = render.diff_to_dict(d, reveal=fdp.ConsumeBool())

    elif mode == 1:
        # Untrusted/raw JSON bytes -> FlagConfig.from_future
        raw_text = fdp.ConsumeUnicodeNoSurrogates(fdp.remaining_bytes())
        try:
            obj = json.loads(raw_text)
        except (json.JSONDecodeError, RecursionError, ValueError):
            return
        if not isinstance(obj, dict):
            return
        try:
            cfg = models.FlagConfig.from_future(1, "raw_fuzz", obj)
        except (KeyError, TypeError, ValueError):
            return
        _ = hashing.flag_hash(cfg)
        _ = diff_flag(cfg, cfg, prune=True)

    elif mode == 2:
        # Render / scalar unwrapping / secret detection / compact_json
        name = fdp.ConsumeUnicodeNoSurrogates(40)
        val = fdp.ConsumeUnicodeNoSurrogates(fdp.remaining_bytes())
        _ = render._unwrap_scalar(val)
        _ = render._looks_secret(name, val)
        out_json = render.compact_json({"plan_id": "p1", "before": val, "after": {"value": val}})
        assert json.loads(out_json)["before"] == val

    else:
        # Corrupted/fuzzed stored plan JSON in SQLite -> approval integrity must fail cleanly as ApprovalError
        bad_after = fdp.ConsumeUnicodeNoSurrogates(fdp.remaining_bytes())
        with tempfile.TemporaryDirectory() as td:
            st = Store(str(Path(td) / "fuzz.db"))
            try:
                pid = st.create_plan(
                    source_env_id=1,
                    source_env_key="s",
                    target_env_id=2,
                    target_env_key="t",
                    plan_hash="0" * 64,
                    reason="r",
                    requester="mann",
                    expected_items=1,
                )
                st.save_snapshot(pid, 1, {"environment_default": {"enabled": False, "value": None}, "segment_overrides": []})
                st._c.execute(
                    "INSERT INTO plan_items (plan_id, feature_id, feature_name, action, before_json, after_json) VALUES (?,?,?,?,?,?)",
                    (pid, 1, "f", "change", "{}", bad_after),
                )
                st._c.commit()
                try:
                    approval.approve(st, pid, "vedang", approvers=("vedang",))
                except approval.ApprovalError:
                    pass
            finally:
                st.close()


def main() -> None:
    with tempfile.TemporaryDirectory() as cdir:
        corpus = Path(cdir)
        _seed_corpus(corpus)
        argv = sys.argv[:1] + [str(corpus)] + sys.argv[1:]
        atheris.Setup(argv, TestOneInput)
        atheris.Fuzz()


if __name__ == "__main__":
    main()
