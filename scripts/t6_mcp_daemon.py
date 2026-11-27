"""Persistent stdio MCP client daemon & thin CLI caller for T6 agent-surface evaluation.

Each eval run starts ONE live `uv run python -m flagpromote.server` child process over
mcp.client.stdio and serves `list-tools` / `call` requests over a Unix domain socket,
recording every raw wire call, response, latency, error flag, and byte/token estimate
into `mcp_trace.jsonl`.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import math
import os
import signal
import sys
import time
from pathlib import Path

from mcp.client.session import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

REPO_ROOT = Path(__file__).resolve().parents[1]


def est_tokens(text: str) -> int:
    if not text:
        return 0
    return max(1, math.ceil(len(text) / 4))


async def _run_daemon(run_dir: Path) -> None:
    env_file = run_dir / "server_env.json"
    sock_path = run_dir / "mcp.sock"
    trace_path = run_dir / "mcp_trace.jsonl"
    ready_path = run_dir / "daemon.ready"

    server_env = {**os.environ, **json.loads(env_file.read_text())}
    if sock_path.exists():
        sock_path.unlink()

    params = StdioServerParameters(
        command="uv",
        args=["run", "python", "-m", "flagpromote.server"],
        cwd=str(REPO_ROOT),
        env=server_env,
    )

    stop_event = asyncio.Event()
    seq = {"n": 0}

    def _log_trace(entry: dict) -> None:
        with trace_path.open("a") as fh:
            fh.write(json.dumps(entry) + "\n")

    async with stdio_client(params) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()

            async def handle_conn(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
                try:
                    raw = await reader.readline()
                    if not raw:
                        return
                    req = json.loads(raw.decode("utf-8"))
                    cmd = req.get("cmd")
                    seq["n"] += 1
                    t0 = time.monotonic()

                    if cmd == "shutdown":
                        resp = {"ok": True}
                        writer.write((json.dumps(resp) + "\n").encode("utf-8"))
                        await writer.drain()
                        stop_event.set()
                        return

                    if cmd == "list-tools":
                        tools_res = await session.list_tools()
                        payload = [
                            {
                                "name": t.name,
                                "description": t.description,
                                "inputSchema": getattr(t, "input_schema", getattr(t, "inputSchema", {})),
                                "annotations": t.annotations.model_dump(exclude_none=True)
                                if t.annotations else None,
                            }
                            for t in tools_res.tools
                        ]
                        out_txt = json.dumps(payload)
                        dt_ms = round((time.monotonic() - t0) * 1000.0, 2)
                        _log_trace({
                            "seq": seq["n"],
                            "method": "tools/list",
                            "tool": None,
                            "args": {},
                            "is_error": False,
                            "latency_ms": dt_ms,
                            "req_chars": len(raw),
                            "resp_chars": len(out_txt),
                            "est_tokens_in": est_tokens(raw.decode("utf-8")),
                            "est_tokens_out": est_tokens(out_txt),
                        })
                        writer.write((json.dumps({"ok": True, "tools": payload}) + "\n").encode("utf-8"))
                        await writer.drain()
                        return

                    if cmd == "call":
                        tool = req["tool"]
                        args = req.get("args") or {}
                        res = await session.call_tool(tool, args)
                        text = "".join(getattr(c, "text", "") for c in res.content)
                        dt_ms = round((time.monotonic() - t0) * 1000.0, 2)
                        arg_txt = json.dumps(args)
                        _log_trace({
                            "seq": seq["n"],
                            "method": "tools/call",
                            "tool": tool,
                            "args": args,
                            "is_error": bool(res.is_error),
                            "latency_ms": dt_ms,
                            "req_chars": len(tool) + len(arg_txt),
                            "resp_chars": len(text),
                            "est_tokens_in": est_tokens(f"{tool}:{arg_txt}"),
                            "est_tokens_out": est_tokens(text),
                            "result_preview": text[:400],
                        })
                        writer.write((json.dumps({
                            "ok": True,
                            "is_error": bool(res.is_error),
                            "text": text,
                        }) + "\n").encode("utf-8"))
                        await writer.drain()
                        return

                    writer.write((json.dumps({"ok": False, "error": f"unknown cmd {cmd}"}) + "\n").encode("utf-8"))
                    await writer.drain()
                except Exception as e:
                    writer.write((json.dumps({"ok": False, "error": repr(e)}) + "\n").encode("utf-8"))
                    await writer.drain()
                finally:
                    writer.close()

            server = await asyncio.start_unix_server(handle_conn, path=str(sock_path))
            ready_path.write_text(str(os.getpid()))
            loop = asyncio.get_running_loop()
            for sig in (signal.SIGTERM, signal.SIGINT):
                try:
                    loop.add_signal_handler(sig, stop_event.set)
                except NotImplementedError:
                    pass
            async with server:
                await stop_event.wait()


def _send_cmd(run_dir: Path, payload: dict) -> dict:
    import socket

    sock_path = run_dir / "mcp.sock"
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
        s.settimeout(30.0)
        s.connect(str(sock_path))
        s.sendall((json.dumps(payload) + "\n").encode("utf-8"))
        chunks: list[bytes] = []
        while True:
            buf = s.recv(65536)
            if not buf:
                break
            chunks.append(buf)
            if b"\n" in buf:
                break
        line = b"".join(chunks).decode("utf-8").splitlines()[0]
        return json.loads(line)


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="mode", required=True)

    d_p = sub.add_parser("daemon")
    d_p.add_argument("--run-dir", required=True)

    c_p = sub.add_parser("client")
    c_p.add_argument("--run-dir", required=True)
    c_sub = c_p.add_subparsers(dest="cmd", required=True)
    c_sub.add_parser("list-tools")
    call_p = c_sub.add_parser("call")
    call_p.add_argument("tool")
    call_p.add_argument("args_json", nargs="?", default="{}")
    c_sub.add_parser("shutdown")

    ns = ap.parse_args()
    run_dir = Path(ns.run_dir)
    if ns.mode == "daemon":
        asyncio.run(_run_daemon(run_dir))
        return 0

    if ns.cmd == "list-tools":
        resp = _send_cmd(run_dir, {"cmd": "list-tools"})
        if not resp.get("ok"):
            print(json.dumps(resp), file=sys.stderr)
            return 1
        print(json.dumps(resp["tools"], indent=2))
        return 0
    if ns.cmd == "call":
        args = json.loads(ns.args_json)
        resp = _send_cmd(run_dir, {"cmd": "call", "tool": ns.tool, "args": args})
        if not resp.get("ok"):
            print(json.dumps(resp), file=sys.stderr)
            return 1
        print(json.dumps({"is_error": resp["is_error"], "text": resp["text"]}))
        return 0
    if ns.cmd == "shutdown":
        resp = _send_cmd(run_dir, {"cmd": "shutdown"})
        print(json.dumps(resp))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
