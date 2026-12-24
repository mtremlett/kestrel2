"""SCRATCH, never merged: the power table of ladder step 6 on planted books of 20 years, no real
price read. python power.py <first> <past> <out.json> [procs]. Kinds and candidates are fixed here."""
import json, math, sys, time
from multiprocessing import Pool
import numpy as np
from lab import judge_board as jb, judge_book, judge_costs, judge_final as jf, judge_rates as r
from lab import judge_rung_market as jm
from lab.judge_holdings import Holdings
from lab.judge_planted import FIRST_CLOSE, HELD, PERIOD, GIVE_BACK
from lab.judge_rung import BOOK_PENCE
from lab.worlds import SWING, YEAR

YEARS, MARKET = 20, 0.5   # the market's own yearly Sharpe over cash (US shares: 0.51)
KINDS = {  # kind: (true yearly leftover edge after costs and after the market; None = a fake that
    # still pays its costs, market exposure)
    "edge-0": (0.0, True), "edge-0.2": (0.2, True), "edge-0.4": (0.4, True), "edge-0.7": (0.7, True),
    "edge-1.0": (1.0, True), "fake-pays-costs": (None, True), "fake-no-market": (0.0, False),
    "rider": (None, True),
}

def market(kind, seed):
    edge, up = KINDS[kind]
    n = YEARS * YEAR
    noise = SWING * np.random.default_rng((seed, 24)).standard_normal(n)
    lift = MARKET * SWING / math.sqrt(YEAR) if up else 0.0
    stake = judge_book.TAKEN / judge_book.FULL
    held = np.arange(n) % PERIOD < HELD
    c = judge_book.Costs()
    days = HELD * YEAR / PERIOD
    paid = YEAR / PERIOD * 2 * stake * (c.commission_bp + c.half_spread_bp) / judge_book.FULL
    vol = stake / 2 * SWING * math.sqrt(YEAR)  # of what is left after half the line is taken off
    rise = 0.0 if edge is None else (edge * vol + paid) / (stake / 2 * days * (2 + GIVE_BACK - 1))
    if kind == "rider":
        w = np.full((n, 1), judge_book.TAKEN, dtype=np.int64)
        moves = noise + lift
    else:
        w = np.where(held, judge_book.TAKEN, 0).astype(np.int64)[:, None]
        y = np.concatenate(([False], held[:-1]))
        moves = noise + lift + np.where(y, rise, -GIVE_BACK * rise)
    moves = moves - SWING**2 / 2
    return np.rint(FIRST_CLOSE * np.exp(np.cumsum(moves))).astype(np.int64)[:, None], w

def one(job):
    kind, seed = job
    line, w = market(kind, seed)
    closes, days = r.handed(line, w, seed, kind != "rider")
    got = jb.asked_whole(r.ON_BOARD, closes, days)
    h = Holdings(r.ON_BOARD, closes, days)
    left = jm.left(h)
    cost = judge_costs.read(closes, h.held(), BOOK_PENCE, judge_book.Costs())
    s = got.said
    p, l, v, k = s["costs"], s["luck"], s["survival"], s["walk"]
    return [kind, seed, got.final.verdict.name if got.final else "NONE", list(got.final.refused) if got.final else [],
            dict(left_t=left and left[0], left_a=left and left[1], doubled=cost.doubled, own=p.figure, hold=p.mark,
                 luck=l.figure, size=v.size, walk=k.figure, walk_ok=k.passed, crash=s["crash"].passed)]

if __name__ == "__main__":
    a, b, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    jobs = [(k, s) for s in range(a, b) for k in KINDS]
    t = time.time()
    with Pool(int(sys.argv[4]) if len(sys.argv) > 4 else 4) as pool:
        rows = pool.map(one, jobs, chunksize=1)
    json.dump(rows, open(out, "w"))
    print(len(rows), round(time.time() - t), "s")
