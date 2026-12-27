import json, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
part, parts = map(int, sys.argv[1].split("/")); root = Path.cwd(); out = Path(sys.argv[2]); out.mkdir(exist_ok=True)
w = json.loads(Path("tracing/seconds.json").read_text())
files = sorted((p.name for p in Path("tests/unit").glob("test_*.py")), key=lambda n: (-w.get(n, 5.0), n))
load = [0.0] * parts; mine = []
for n in files:
    i = load.index(min(load)); load[i] += w.get(n, 5.0) + 4
    if i == part - 1: mine.append(n)
def one(n):
    env = {**os.environ, "PYTHONPATH": str(root / "tracing"), "TRACE_ROOT": str(root), "TRACE_OUT": str(out / (n + ".txt"))}
    t = time.time()
    r = subprocess.run([sys.executable, "-m", "pytest", f"tests/unit/{n}", "-q", "-p", "no:cacheprovider", "-p", "no:xdist"], env=env, capture_output=True, text=True)
    print(n, r.returncode, round(time.time() - t, 1), flush=True)
    if r.returncode: print(r.stdout[-1500:], r.stderr[-300:], flush=True)
with ThreadPoolExecutor(4) as pool: list(pool.map(one, mine))
