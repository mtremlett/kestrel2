"""SCRATCH: reads the power table and applies the candidates and targets FIXED HERE before the count
was started. Seeds 2000-2199 of every kind. python choose.py <rows.json>..."""
import json, sys
from collections import defaultdict
CUTS = [None, 0.0, 0.5, 1.0, 1.25, 1.5, 1.75, 2.0, 2.25, 2.5, 2.75, 2.96, 3.16]
# door A: today's paper door and leftover >= cut errors; door B: today's without "beats holding the
# same lines", and leftover >= cut (None = no leftover asked)
def paper(row, door, cut):
    v, f = row[2], row[4]
    base = v in ("PASSED", "PAPER_TRIAL")
    if door == "B":
        base = v == "PASSED" or (f["doubled"] > 0 and f["size"] and f["size"] > 0 and f["luck"] is not None and f["walk"] is not None)
    return bool(base and (cut is None or (f["left_t"] is not None and f["left_t"] >= cut)))
FAKES, RIDE = ("edge-0", "fake-pays-costs", "fake-no-market"), "rider"
def table(rows):
    by = defaultdict(list)
    for r in rows: by[r[0]].append(r)
    assert all(len({x[1] for x in v}) == len(v) == 200 for v in by.values()), {k: len(v) for k, v in by.items()}
    kinds = list(by)
    print("| Paper door | leftover cut | " + " | ".join(kinds) + " | meets all |"); print("|" + "---|" * (len(kinds) + 3))
    print("| REAL MONEY today | 2.96 | " + " | ".join(str(sum(x[2] == "PASSED" for x in by[k])) for k in kinds) + " | |")
    met = []
    for door in "AB":
        for cut in CUTS:
            n = {k: sum(paper(x, door, cut) for x in by[k]) for k in kinds}
            ok = all(n[k] == 0 for k in FAKES) and n[RIDE] <= 2 and n["edge-0.4"] >= 100
            if ok: met.append((door, cut))
            print(f"| {door}{' (today)' if door == 'A' and cut is None else ''} | {cut if cut is not None else 'none'} | " + " | ".join(str(n[k]) for k in kinds) + f" | {'YES' if ok else 'no'} |")
    print("\nMeet all:", met or "NONE")
if __name__ == "__main__":
    table([r for f in sys.argv[1:] for r in json.load(open(f))])
