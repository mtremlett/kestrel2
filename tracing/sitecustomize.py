"""Count only: every file of the checkout a test's process opens or lists."""
import os, sys, threading
_R = os.environ.get("TRACE_ROOT"); _O = os.environ.get("TRACE_OUT")
if _R and _O:
    _seen = set(); _in = threading.local()
    def _say(kind, what):
        k = (kind, what)
        if k in _seen: return
        _seen.add(k)
        fd = os.open(_O, os.O_APPEND | os.O_CREAT | os.O_WRONLY)
        try: os.write(fd, f"{kind}\t{what}\n".encode("utf-8", "replace"))
        finally: os.close(fd)
    def _hook(event, args):
        if event not in ("open", "os.listdir", "os.scandir", "subprocess.Popen"): return
        if getattr(_in, "on", False): return
        _in.on = True
        try:
            if event == "subprocess.Popen":
                a = args[1]; a = a if isinstance(a, str) else " ".join(map(str, a))
                if "git" in a[:80]: _say("git", a[:300].replace("\n", " ") + " @" + str(args[2]))
                return
            p = args[0]
            if p is None: p = "."
            if isinstance(p, int): return
            p = os.path.abspath(os.fsdecode(p))
            if p == _R or p.startswith(_R + "/"):
                m = args[1] if event == "open" else ""
                if isinstance(m, str) and any(c in m for c in "wax"): return
                f = sys._getframe(1); keyed = False
                while f is not None and not keyed:
                    keyed = f.f_code.co_filename.endswith("/lab/cell.py") and f.f_code.co_name in ("_parsed", "_listed"); f = f.f_back
                _say("cell" if keyed else "open" if event == "open" else "list", p[len(_R) + 1:])
        except Exception: pass
        finally: _in.on = False
    sys.addaudithook(_hook)
