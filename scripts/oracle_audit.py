"""T1 oracle audit: classify each test function's strongest assertion by static analysis.
Usage: python scripts/oracle_audit.py tests [rows.json]"""
import ast, sys, pathlib, json, re
root = pathlib.Path(sys.argv[1])
LIVE_FIX = {"world", "cli_env", "_live", "mcp_env"}
rows = []
for f in sorted(root.rglob("test_*.py")):
    src = f.read_text()
    tree = ast.parse(src)
    # module-level helper functions that read flagsmith
    helpers = {}
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and not n.name.startswith("test_"):
            helpers[n.name] = ast.get_source_segment(src, n) or ""
    for n in ast.walk(tree):
        if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) or not n.name.startswith("test_"):
            continue
        body = ast.get_source_segment(src, n) or ""
        args = {a.arg for a in n.args.args}
        live = bool(args & LIVE_FIX)
        asserts = sum(isinstance(x, ast.Assert) for x in ast.walk(n))
        raises = len(re.findall(r"pytest\.raises", body))
        sleeps = len(re.findall(r"\bsleep\(", body))
        # expand helper calls one level
        called = [h for h in helpers if re.search(rf"\b{h}\(", body)]
        ext = body + "\n".join(helpers[h] for h in called)
        raw_http = bool(re.search(r"httpx\.(get|request|Client)|environment-document|/flags/", ext))
        readback = bool(re.search(r"\.get_flag(_raw)?\(|evaluate_transient|api\(\s*\"GET\"", ext))
        # does an assert line reference a read-back variable? approximate: assert after get_flag
        if not live:
            cls = "unit-literal" if asserts or raises else "smoke"
        elif raw_http or args & {"oracle", "src_oracle"}:  # depth/conftest EnvDocOracle = raw httpx
            cls = "independent"
        elif readback:
            cls = "own-client-readback"
        elif asserts or raises:
            cls = "own-output"
        else:
            cls = "smoke"
        rows.append(dict(file=str(f.relative_to(root)), test=n.name, live=live, cls=cls, asserts=asserts,
                         raises=raises, sleeps=sleeps))
json.dump(rows, open(sys.argv[2], "w"), indent=1) if len(sys.argv) > 2 else None
from collections import Counter, defaultdict
print("total", len(rows), Counter(r["cls"] for r in rows))
per = defaultdict(Counter)
for r in rows: per[r["file"]][r["cls"]] += 1
for k, v in per.items(): print(k, dict(v))
print("zero-assert (no assert, no raises):", [(r["file"], r["test"]) for r in rows if r["asserts"]==0 and r["raises"]==0])
print("asserts-only-raises:", [(r["file"], r["test"]) for r in rows if r["asserts"]==0 and r["raises"]>0])
import statistics
a=[r["asserts"]+r["raises"] for r in rows]; print("checks/test mean", round(statistics.mean(a),2), "median", statistics.median(a), "min", min(a), "max", max(a))
print("sleep tests", [(r["file"], r["test"], r["sleeps"]) for r in rows if r["sleeps"]])
