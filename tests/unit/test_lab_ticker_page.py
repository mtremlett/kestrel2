"""A ticker's page: the best settings of a family by yearly return after costs (RB-912)."""

from collections.abc import Sequence
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from test_lab_grid_search import _hours
from test_strategy import _walk

from desk import bars as desk_bars
from desk import venues
from desk.lines import Line
from desk.spans import Timed
from desk.store import Bar
from lab import grid_search, history_bars, search_waves, ticker_page
from lab.worlds import YEAR

SETTINGS = ((5, 21), (9, 21), (12, 50), (20, 100), (30, 150))


def test_a_tickers_page_ranks_the_searchs_own_rows_by_yearly_return_with_what_he_asked_beside(
    tmp_path: Path,
) -> None:
    """`best(found, bars, n)` gives the search's n highest yearly returns, highest first, each
    with its fall, trades, share of days held, holding the line's yearly return and the tries;
    `page(family, symbol, best)` shows them, labelled as chosen on their own days."""
    bars = _walk(3, 800)
    found = grid_search.search("ema_cross", bars, SETTINGS, tmp_path / "rows")
    best = ticker_page.best(found, bars, 3)
    figured = [r for r in found.rows if r.yearly is not None]
    ranked = sorted(figured, key=lambda r: r.yearly or 0.0, reverse=True)[:3]
    assert len(best) == 3
    assert [(b.setting, b.stop) for b in best] == [(r.setting, r.stop) for r in ranked]
    last = len(bars) - 1
    hold = float(bars[-1].close) / float(bars[0].open) * (1 - grid_search.LEG) ** 2
    for b, r in zip(best, ranked, strict=True):
        assert (b.yearly, b.fall) == (r.yearly, r.fall)
        assert b.trades == sum(1 for t in r.trades if t[1] is not None)
        days_in = sum((last if sold is None else sold) - bought for bought, sold, *_ in r.trades)
        assert b.held == pytest.approx(days_in / len(bars))
        assert b.holding == pytest.approx(hold ** (YEAR / len(bars)) - 1)
        assert b.tries == found.tried
    text = ticker_page.page("ema_cross", "XYZ", best)
    assert "chosen on its own days" in text
    assert f"best of {found.tried} tries" in text
    for b in best:
        assert f"{b.yearly:.1%}" in text
        assert f"{b.fall:.1%}" in text


def test_one_call_writes_a_tickers_page_whose_top_three_are_the_searchs_own_with_later_years_beside(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`write(family, symbol, bars, settings, folder, first)` searches the bars before `first`
    alone, writes the page to a file in `folder` and gives its path; each top setting's line
    carries its yearly return on the bars from `first` on, which never chose it."""
    bars = _walk(3, 1000)
    first = bars[800].day
    early, later = bars[:800], bars[800:]
    folder = tmp_path / "pages"
    written = ticker_page.write("ema_cross", "XYZ", bars, SETTINGS, folder, first)
    assert written.is_file()
    assert written.parent == folder
    text = written.read_text(encoding="utf-8")
    own = grid_search.search("ema_cross", early, SETTINGS, tmp_path / "own.jsonl")
    top = ticker_page.best(own, early, 3)
    assert len(top) == 3
    unseen = grid_search.search(
        "ema_cross", later, [b.setting for b in top], tmp_path / "later.jsonl"
    )
    for i, b in enumerate(top, 1):
        line = next(ln for ln in text.splitlines() if ln.startswith(f"{i}. "))
        assert line.startswith(f"{i}. {b.setting} stop {b.stop}: {b.yearly:.1%} a year")
        row = next(r for r in unseen.rows if (r.setting, r.stop) == (b.setting, b.stop))
        words = "not figured" if row.yearly is None else f"{row.yearly:.1%} a year"
        assert f"on later unused years {words}" in line
    assert "chosen on its own days" in text
    capsys.readouterr()
    again = ticker_page.write("ema_cross", "XYZ", bars, SETTINGS, folder, first)
    assert again == written
    assert again.read_text(encoding="utf-8") == text
    said = [ln for ln in capsys.readouterr().out.splitlines() if "settings tried" in ln]
    assert said
    assert all("ema_cross: 0 settings tried" in ln for ln in said)


def test_no_later_bars_say_not_figured_and_no_earlier_bars_are_refused(tmp_path: Path) -> None:
    """A first day past the last bar leaves every later figure "not figured"; one before the
    first bar leaves nothing to choose on and is refused by name."""
    bars = _walk(3, 400)
    past = bars[-1].day + timedelta(days=366)
    text = ticker_page.write("ema_cross", "XYZ", bars, SETTINGS, tmp_path, past).read_text("utf-8")
    assert "on later unused years not figured" in text
    with pytest.raises(ValueError, match="XYZ"):
        ticker_page.write("ema_cross", "XYZ", bars, SETTINGS, tmp_path, bars[0].day)


def test_a_different_split_never_reads_the_kept_rows_of_another(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Rows kept for one split are not reused for another: a later `first` searches again."""
    bars = _walk(3, 1000)
    ticker_page.write("ema_cross", "XYZ", bars, SETTINGS, tmp_path, bars[700].day)
    capsys.readouterr()
    ticker_page.write("ema_cross", "XYZ", bars, SETTINGS, tmp_path, bars[800].day)
    said = [ln for ln in capsys.readouterr().out.splitlines() if "settings tried" in ln]
    assert said
    assert not any("ema_cross: 0 settings tried" in ln for ln in said)


def test_one_page_holds_every_searched_familys_own_top_three_for_a_ticker(tmp_path: Path) -> None:
    """`write_every(symbol, bars, families, folder, first)` writes one page in `folder` that holds,
    for each family, exactly the page `write` gives for it alone: its own top three by yearly
    return after costs, with later unused years beside and the chosen-on-its-own-days label."""
    families = {"ema_cross": SETTINGS, "roc": ((10, 0), (20, 5), (50, 10), (100, 2))}
    bars = _walk(3, 1000)
    first = bars[800].day
    folder = tmp_path / "pages"
    written = ticker_page.write_every("XYZ", bars, families, folder, first)
    assert written.is_file()
    assert written.parent == folder
    text = written.read_text(encoding="utf-8")
    for family, settings in families.items():
        alone = ticker_page.write(family, "XYZ", bars, settings, tmp_path / family, first)
        own = alone.read_text(encoding="utf-8").strip()
        assert own.count("\n") >= 3, f"{family}: fewer than three settings on its own page"
        assert own in text, f"{family}: its own top three are not on the ticker's page"


def test_the_page_command_finds_his_own_lines_and_tells_london_from_new_york(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`main` finds his watched 3LGO written 3lgo.l, takes bare AEP as New York's and AEP.L as
    London's, writes the two AEP pages to two files, and refuses a name it does not know."""
    asked: list[tuple[str, str]] = []

    class Held:
        def __init__(self, path: Path, sealed: bool = False) -> None:
            assert sealed and path

        def __call__(self, line: Line) -> Sequence[Bar]:
            asked.append((line.symbol, line.venue))
            return _walk(3, 600)

    monkeypatch.setattr(history_bars, "Daily", Held)
    monkeypatch.setattr(search_waves, "settings", lambda _: ((5, 21), (9, 21)))
    env = {"KESTREL2_DATA": str(tmp_path)}
    written = []
    for name in ("3lgo.l", "AEP", "AEP.L"):
        capsys.readouterr()
        assert ticker_page.main(["ema_cross", name], env) == 0
        written.append(Path(capsys.readouterr().out.strip().splitlines()[-1]))
    assert asked == [("3LGO", "LSE"), ("AEP", "US"), ("AEP", "LSE")]
    assert all(p.is_file() for p in written)
    assert written[1] != written[2]
    with pytest.raises(ValueError, match="ZZZQ"):
        ticker_page.main(["ema_cross", "ZZZQ"], env)


def _page_over(
    bar: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`main([family, ticker, "1h"|"4h"])` reads those bars from the store, none after the
    sealed year and never its daily bars; it writes a page file named for the hour whose top
    three are the search's own on the earlier two thirds of the days, holding counted in days."""
    hours = _hours()
    asked: list[tuple[str, str, str, datetime]] = []

    def timed(*given: object) -> Sequence[Timed]:
        _, line, span, _, end = given
        assert isinstance(line, Line) and isinstance(span, str) and isinstance(end, datetime)
        asked.append((line.symbol, line.venue, span, end))
        return hours

    class Never:
        def __init__(self, *_: object, **__: object) -> None:
            raise AssertionError("an intraday page read the line's daily bars")

    settings = ((5, 21), (9, 21), (12, 50), (20, 100))
    monkeypatch.setattr(desk_bars, "timed", timed)
    monkeypatch.setattr(history_bars, "Daily", Never)
    monkeypatch.setattr(search_waves, "settings", lambda _: settings)
    env = {"KESTREL2_DATA": str(tmp_path)}
    capsys.readouterr()
    assert ticker_page.main(["ema_cross", "3lgo.l", bar], env) == 0
    written = Path(capsys.readouterr().out.strip().splitlines()[-1])
    assert written.is_file()
    assert bar in written.name
    sealed = datetime.combine(history_bars.SEALED_TO + timedelta(1), time(), UTC)
    assert asked == [("3LGO", "LSE", bar, sealed)]
    days: list[date] = sorted({h.start.date() for h in hours})
    first = days[len(days) * 2 // 3]
    early = [h for h in hours if h.start.date() < first]
    found = grid_search.search("ema_cross", early, settings, tmp_path / "own.jsonl")
    figured = [r for r in found.rows if r.yearly is not None and r.fall is not None]
    ranked = sorted(figured, key=lambda r: r.yearly or 0.0, reverse=True)[:3]
    assert len(ranked) == 3
    text = written.read_text(encoding="utf-8")
    for r in ranked:
        assert f"{r.setting} stop {r.stop}: {r.yearly:.1%} a year" in text, r
    hold = float(early[-1].close) / float(early[0].open) * (1 - grid_search.LEG) ** 2
    covered = len({h.start.date() for h in early})
    assert f"holding the line {hold ** (YEAR / covered) - 1:.1%} a year" in text


def test_the_page_command_gives_a_tickers_page_over_its_hours_in_a_file_named_for_the_hour(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The page command asked for 1h bars gives their page (`_page_over`)."""
    _page_over("1h", tmp_path, monkeypatch, capsys)


def test_the_page_command_gives_a_tickers_page_over_its_four_hour_bars_in_a_file_named_for_them(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The page command asked for 4h bars gives their page (`_page_over`)."""
    _page_over("4h", tmp_path, monkeypatch, capsys)


def test_the_every_family_page_opens_with_the_tickers_top_three_across_all_families(
    tmp_path: Path,
) -> None:
    """`write_every` opens with the three highest yearly returns over every family's rows chosen
    on the earlier days, each naming its family, setting and stop, each the best of all the
    families' tries together; each family's own page follows."""
    families = {"ema_cross": SETTINGS, "roc": ((10, 0), (20, 5), (50, 10), (100, 2))}
    bars = _walk(3, 1000)
    first = bars[800].day
    early = bars[:800]
    pooled = []
    total = 0
    for family, settings in families.items():
        found = grid_search.search(family, early, settings, tmp_path / f"{family}.jsonl")
        total += found.tried
        pooled += [(family, r) for r in found.rows if r.yearly is not None and r.fall is not None]
    ranked = sorted(pooled, key=lambda p: p[1].yearly or 0.0, reverse=True)[:3]
    assert len(ranked) == 3
    written = ticker_page.write_every("XYZ", bars, families, tmp_path / "pages", first)
    opening = written.read_text(encoding="utf-8").split("\n\n")[0].splitlines()
    assert "every family" in opening[0], opening[0]
    tops = [ln for ln in opening if ln[:3] in ("1. ", "2. ", "3. ")]
    assert len(tops) == 3, opening
    for i, (line, (_, best)) in enumerate(zip(tops, ranked, strict=True), 1):
        named = [
            f"{i}. {f} {r.setting} stop {r.stop}: {r.yearly:.1%} a year"
            for f, r in pooled
            if f"{r.yearly:.1%}" == f"{best.yearly:.1%}"
        ]
        assert any(line.startswith(n) for n in named), line
        assert f"best of {total} tries" in line, line


def test_the_best_three_across_families_stand_beside_holding_the_line_and_their_fall(
    tmp_path: Path,
) -> None:
    """A return alone says nothing: the opening three show what he needs to judge it."""
    families = {"ema_cross": ((5, 21), (9, 21), (12, 50)), "roc": ((10, 0), (20, 5), (50, 10))}
    bars = _walk(3, 1000)
    early = bars[:800]
    beside = {}
    for family, settings in families.items():
        found = grid_search.search(family, early, settings, tmp_path / f"{family}.jsonl")
        for b in ticker_page.best(found, early, len(found.rows)):
            beside[f"{family} {b.setting} stop {b.stop}:"] = (
                f"worst fall {b.fall:.1%}",
                f"{b.trades} trades",
                f"in the market {b.held:.0%} of days",
                f"holding the line {b.holding:.1%} a year",
            )
    written = ticker_page.write_every("XYZ", bars, families, tmp_path / "pages", bars[800].day)
    opening = written.read_text(encoding="utf-8").split("\n\n")[0]
    assert "none was tested on unseen years" in opening, opening
    tops = [ln for ln in opening.splitlines() if ln[:3] in ("1. ", "2. ", "3. ")]
    assert len(tops) == 3, opening
    for line in tops:
        (words,) = [v for k, v in beside.items() if f" {k}" in line]
        for each in words:
            assert each in line, line


def test_each_settings_later_years_stand_beside_holding_the_line_over_those_same_years(
    tmp_path: Path,
) -> None:
    """A later return alone says nothing: beside it stands what holding the line made over the
    same unused days, after the same costs, so a setting that only rode the market is seen."""
    bars = _walk(3, 900)
    first = bars[600].day
    text = ticker_page.family_page("ema_cross", "X", bars, SETTINGS, tmp_path / "rows", first)
    later = [b for b in bars if b.day >= first]
    hold = float(later[-1].close) / float(later[0].open) * (1 - grid_search.LEG) ** 2
    yearly = hold ** (YEAR / len(later)) - 1
    rows = [row for row in text.splitlines() if "on later unused years" in row]
    assert len(rows) == 3, text
    for row in rows:
        after = row.split("on later unused years ")[1]
        assert after.endswith(f"holding the line {yearly:.1%} a year"), row


def test_the_page_command_tries_each_waves_neighbourhood_in_the_waves_order(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RB-1114: a page reads the waves' neighbourhoods, never an indicator's whole range."""
    end = history_bars.SEALED_TO
    days = venues.sessions("LSE", end - timedelta(200), end)
    prices = [Decimal(50 + n % 7) for n in range(len(days))]
    held = [Bar(d, p, p + 1, p - 1, p, 1000) for d, p in zip(days, prices, strict=True)]
    store = history_bars.database(tmp_path)
    with desk_bars.writing(store, desk_bars.Source.ARCHIVE) as opened:
        opened.days(ticker_page.find("VUSA.L"), held)
    asked: dict[str, list[tuple[int, ...]]] = {}

    def search(family: str, _: object, settings: list[tuple[int, ...]], *__: object) -> object:
        asked[family] = list(settings)
        return grid_search.Searched((), 0)

    monkeypatch.setattr(grid_search, "search", search)
    env = {"KESTREL2_DATA": str(tmp_path)}
    assert ticker_page.main(["VUSA.L"], env) == 0
    assert list(asked) == list(search_waves.WAVES), "the waves' own order, price first"
    assert asked == {family: search_waves.settings(family) for family in search_waves.WAVES}

    asked.clear()
    assert ticker_page.main(["ema_cross", "VUSA.L"], env) == 0
    assert asked == {"ema_cross": search_waves.settings("ema_cross")}
