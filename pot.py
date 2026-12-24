"""SCRATCH, UNOFFICIAL. python pot.py shard <k> <of> | join <files> | python pot.py real
The pooled judge of #6618 on the 93, with an idle guard and a re-sizing charge (lab/judge_portfolio.py here).
`real` cuts every day from 2022 on before anything is computed."""
import json, pickle, sys, time
from collections import Counter
from datetime import date
from multiprocessing import Pool
import numpy as np
from lab import judge_portfolio as jp
from lab.judge_portfolio import Plain, Said

CUT, DAYS, N, YEAR, SWING = date(2022, 1, 1), 4005, 93, 252, 0.01
OUT = "C:/tmp/r1013/pot-out/"

def world(rng):
    """Nine risky funds, linked 0.5, each a yearly Sharpe near 0.5, and cash; the yardsticks as `main` makes them."""
    common = rng.standard_normal((DAYS, 1))
    funds = SWING * (0.5**0.5 * common + 0.5**0.5 * rng.standard_normal((DAYS, 9)) + 0.5 / YEAR**0.5)
    market = funds[:, 0]
    known = np.concatenate(([1.0], np.cumprod(1 + market)[:-1]))
    return funds, Plain(market, np.column_stack([funds, np.zeros(DAYS)]).mean(axis=1), jp.over_average(market, known))

def drawn(rng, sharpe, corr=0.0, family=N):
    """93 books of a yearly Sharpe, families of `family` moving together by `corr`; a third of a per cent a day."""
    group = rng.standard_normal((DAYS, N // family + 1))[:, np.arange(N) // family]
    x = corr**0.5 * group + (1 - corr) ** 0.5 * rng.standard_normal((DAYS, N))
    return SWING / 3 * (x + sharpe / YEAR**0.5)

def riders(rng, funds, cost):
    """No skill, with the market: each strategy in and out of each fund at random, spells of 5 to 250 days."""
    out = np.zeros((DAYS, N))
    for i in range(N):
        spell = 5 * 50 ** rng.random()
        flips = rng.random((DAYS, 9)) < 1 / spell
        on = (np.cumsum(flips, axis=0) + rng.integers(0, 2, 9)) % 2 == 1
        held = np.vstack([np.zeros((1, 9), bool), on[:-1]])
        out[:, i] = (held * funds).sum(axis=1) / 9
        out[1:, i] -= cost * (held[1:] != held[:-1]).sum(axis=1) / 9
    return out

def idle(rng, books, k=31):
    """The first `k` made near idle: in the market about three days a year, otherwise nothing."""
    books = books.copy()
    books[:, :k] = np.where(rng.random((DAYS, k)) < 3 / YEAR, SWING * rng.standard_normal((DAYS, k)), 0.0)
    return books

KINDS = {  # name: (pools, maker, is a fake)
    "no edge, 93 independent": (200, lambda r, f: drawn(r, 0.0), True),
    "no edge, families of 3 alike 0.8": (200, lambda r, f: drawn(r, 0.0, 0.8, 3), True),
    "no edge, all alike 0.3": (200, lambda r, f: drawn(r, 0.0, 0.3), True),
    "no edge, 31 of 93 near idle": (200, lambda r, f: idle(r, drawn(r, 0.0)), True),
    "no skill with the market, costs paid": (200, lambda r, f: riders(r, f, 0.002), True),
    "no skill with the market, no costs": (200, lambda r, f: riders(r, f, 0.0), True),
    "no skill with the market, 31 near idle": (200, lambda r, f: idle(r, riders(r, f, 0.0)), True),
    "true 0.4 each, 93 independent": (100, lambda r, f: drawn(r, 0.4), False),
    "true 0.4 each, all alike 0.3": (100, lambda r, f: drawn(r, 0.4, 0.3), False),
    "riders plus a true 0.4 of their own": (100, lambda r, f: riders(r, f, 0.0) + drawn(r, 0.4), False),
}

def pool(job):
    kind, i = job
    rng = np.random.default_rng((6618, list(KINDS).index(kind), i))
    funds, plain = world(rng)
    books = KINDS[kind][1](rng, funds)
    got = jp.judge({f"s{j}": books[:, j] for j in range(N)}, plain)
    return kind, got.said.name, got.errors, got.past_market, got.past_holding, got.past_rule, got.bets, len(got.members)

def shard(k, of):
    jobs = [(name, i) for name, (n, _, _) in KINDS.items() for i in range(n)][k::of]
    with Pool() as p:
        json.dump(p.map(pool, jobs, chunksize=2), open(f"count-{k}.json", "w"))

def planted(files):
    t = time.time()
    rows = [r for f in files for r in json.load(open(f))]
    assert Counter(r[0] for r in rows) == {k: n for k, (n, _, _) in KINDS.items()}
    print("| kind | passed | one bet | not passed | middle luck | past market | past holding | past 200-day | bets | members |\n|---|---|---|---|---|---|---|---|---|---|")
    for k in KINDS:
        got = [r for r in rows if r[0] == k]
        c, m = Counter(r[1] for r in got), np.median([r[2:] for r in got], axis=0)
        print(f"| {k} | {c['PASSED']} | {c['ONE_BET']} | {c['NO']} of {len(got)} | " + " | ".join(f"{x:.2f}" for x in m) + " |")
    print(round(time.time() - t), "s")

def number(x):
    """Independent bets of the columns: the square of the sum of the correlation's roots over the sum of their squares."""
    x = x[:, x.std(axis=0) > 1e-9]
    c = np.corrcoef(x.T)
    root = np.clip(np.linalg.eigvalsh(c), 0, None)
    share = root[root > 1e-12] / root.sum()
    off = c[~np.eye(len(c), dtype=bool)]
    return dict(moving=len(c), bets=root.sum() ** 2 / (root**2).sum(), bets_entropy=float(np.exp(-(share * np.log(share)).sum())),
                mean_corr=float(off.mean()), roots_for_90pc=int((np.cumsum(np.sort(share)[::-1]) < 0.9).sum() + 1))

def real():
    from lab import judge_board as jb
    from lab.judge_holdings import Holdings
    lines, whole, closes, days = pickle.loads(open("C:/tmp/r1013/fast-out/bars.pickle", "rb").read())
    keep = sum(d < CUT for d in days)
    whole = [[b for b in whole[l.symbol] if b.day < CUT] for l in lines]
    closes, days = closes[:keep].copy(), days[:keep]
    assert max(days) < CUT and all(b.day < CUT for g in whole for b in g) and all(len(g) == keep == len(closes) for g in whole)
    assert keep == DAYS
    print("days", days[0], days[-1], keep)
    names = json.load(open("C:/Users/mtrem/PYTHON/kestrel2_runner/state/epon.json"))["names"]
    assert len(names) == N
    moves = np.vstack([np.zeros((1, closes.shape[1])), closes[1:] / closes[:-1] - 1])
    over, known = moves - moves[:, -1:], np.concatenate((closes[:1, 0], closes[:-1, 0]))
    plain = Plain(over[:, 0], over.mean(axis=1), jp.over_average(over[:, 0], known.astype(float)))
    books = {}
    for name in names:
        if skipped := jb._catalogue(name, whole, closes, days)[0]:
            raise SystemExit("SKIPPED " + skipped)
        books[name] = Holdings(name, closes, days).own_book()[0].returns
    table = np.column_stack(list(books.values()))
    np.savez(OUT + "books.npz", table=table, plain=np.column_stack(plain), names=np.array(names))
    got = jp.judge(books, plain)
    print(jp.words(got, len(books)))
    member = jp.chosen(table)
    pot, _ = jp.joined(table, member)
    part = jp.parts(jp._risk(table), member)[5 * YEAR:]
    print("pot over cash % a year", 100 * YEAR * pot.mean(), "risk", 100 * pot.std() * YEAR**0.5, "sharpe", pot.mean() / pot.std() * YEAR**0.5,
          "days with no member", int((part.sum(axis=1) == 0).sum()), "of", len(pot), "largest part", part.max(),
          "resize cost % a year", 100 * YEAR * jp.RESIZE * np.abs(np.diff(part, axis=0, prepend=0.0)).sum(axis=1).mean())
    for n, x in plain._asdict().items():
        x = x[5 * YEAR:]
        print(n, "over cash % a year", 100 * YEAR * x.mean(), "sharpe", x.mean() / x.std() * YEAR**0.5)
    for s in range(5 * YEAR, keep, YEAR):
        print(days[s], int(member[s].sum()), "members, largest part", round(float(part[s - 5 * YEAR:s - 4 * YEAR].max()), 3))
    print("members", got.members); print("rests on", got.rests_on)
    x, m = table[YEAR:], over[YEAR:, :-1]
    fit = np.column_stack([np.ones(len(m)), m])
    print("bets, days as they are", number(x))
    one = np.column_stack([np.ones(len(m)), m[:, 0]])
    print("bets, market taken off", number(x - one @ np.linalg.lstsq(one, x, rcond=None)[0]))
    print("bets, all nine funds taken off", number(x - fit @ np.linalg.lstsq(fit, x, rcond=None)[0]))

if __name__ == "__main__":
    if sys.argv[1] == "shard":
        shard(int(sys.argv[2]), int(sys.argv[3]))
    elif sys.argv[1] == "join":
        planted(sys.argv[2:])
    elif sys.argv[1] == "real":
        real()
