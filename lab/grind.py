"""grind - WALKS HIS LINES FIRST, THEN THE RESEARCH LIST, CARRIES ON, AND SAYS ITS DAY.

RB-829. The one search command (`grid_search.search`) runs one family on one line; this walks the
lines in his order (`universe.WATCHLIST`, then the list's others, no line twice), each line kept
in its own file, and called again carries on from the first setting not yet tried. The command
takes the waves in their order (RB-1114, `search_waves`), each wave's whole neighbourhood on
every line before the next. It reads no model and spends no token.
Each call ends with one line: the family, the lines done of those asked, the settings tried,
the settings left, the lines with a setting earning above nothing, the hours left at the speed it
just ran, and each line passed over for no prices before the sealed year (RB-946) or no daily
bars at all (RB-1069), asked again next call and taking none of its settings.

RB-994: a line that has tried all it was asked keeps a small note beside its file, one entry an
asking (a digest of the family, settings, close look and bars): what it held, full or sampled,
its tries, its find and the file's size. The same asking at the same size takes the note and
opens no kept rows; anything else goes as before, so other bars are still refused.

The command's call is a short stretch (`GRIND_STRETCH`): that long in, and something new tried, it
starts no further line, says it stopped, and the next call carries on. Its walk ended, the command
judges what is kept (`grid_queue.main`): each new find goes on the ladder's waiting list once, and
a kept file that cannot be judged is named and ends the command red.

One call reads a line's prices of a time frame once and holds them for every family, up to
`KEPT_BARS` bars in all; a line past that is read again at each asking."""

from __future__ import annotations

import hashlib
import json
import math
import os
import shutil
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import NamedTuple

from desk import bars
from desk.lines import Line
from desk.spans import Timed
from desk.store import Bar
from lab import (
    card_london,
    grid_queue,
    grid_search,
    history_bars,
    known_answers,
    search_waves,
    ticker_page,
    universe,
)
from lab.grid_search import Priced
from lab.presets import STOP_BLOCKS

FRAMES = tuple(n for n in history_bars.READS if n != bars.FIVE)  #: his frames beside the day
ASIDE = "stale"  #: the folder inside the grind's for files of prices since changed


GRIND_STRETCH = 300.0  #: seconds after which the command starts no further line
KEPT_BARS = 2_000_000  #: bars one call holds at the most, to spare the PC's memory


class Note(NamedTuple):
    """What a finished line's note keeps of one asking."""

    held: int  #: settings the file holds
    full: bool  #: every setting of the range tried
    sampled: bool  #: all it was asked tried, the range not
    tries: int  #: rows the file holds, each setting under each stop
    size: int  #: the file's size in bytes when the note was written
    found: bool  #: some setting under some stop earned above nothing after costs


def order(among: Sequence[Line]) -> tuple[Line, ...]:
    """His held lines in his order, then the lines of `among` he did not hold; no line twice."""
    return (*universe.WATCHLIST, *(ln for ln in among if ln not in universe.WATCHLIST))


def run(
    family: str,
    settings: Sequence[tuple[int, ...]],
    lines: Sequence[Line],
    bars_of: Callable[[Line], Sequence[Bar]],
    folder: Path,
    most: int,
) -> str:
    """Search line after line, `most` settings at the most this call, and say the day in a line."""
    return _day(family, settings, lines, bars_of, folder, most)[2]


def walk(
    ranges: Mapping[str, Sequence[tuple[int, ...]]],
    lines: Sequence[Line],
    bars_of: Callable[[Line], Sequence[Bar]],
    folder: Path,
    most: int,
    wide: int = 0,
    frames_of: Mapping[str, Callable[[Line], Sequence[Priced]]] | None = None,
    seconds: float = math.inf,
) -> str:
    """Walk each family in the order given over every line, sharing `most`; one day line each.

    RB-962 (1): with `wide` above 0, every line first gets `wide` settings spread from the first
    to the last of each family's range, and only then the rest, line after line. Given `frames_of`
    (a frame's name to its bars), each line's bars of every frame are walked too, in files named
    with the frame (`-1h`), the wide look of every time frame before any close look. After
    `seconds`, once the call has tried something new, no further line is started."""
    asked, until = most, time.monotonic() + seconds

    def late(now: int) -> bool:
        return asked - most + now > 0 and time.monotonic() >= until

    said: list[str] = []
    every = {"": bars_of, **{f"-{name}": frame for name, frame in (frames_of or {}).items()}}
    room = [KEPT_BARS]  # shared by every frame
    frames = {suffix: _once(frame, room) for suffix, frame in every.items()}
    if wide > 0:
        spent, text = _wide(ranges, lines, frames, folder, most, wide, late)
        said.append(text)
        most -= spent
    for family, settings in ranges.items():
        for suffix, frame in frames.items():
            if late(0):
                said.append("stopped after 5 minutes: the later searches were not opened")
                break
            spent, _, text = _day(family, settings, lines, frame, folder, most, wide, suffix, late)
            said.append(text)
            most -= spent
    said.append(f"tries counted: {tries(folder)}, every setting under each of his stops")
    return "\n".join(said)


def _once(
    bars_of: Callable[[Line], Sequence[Priced]], room: list[int]
) -> Callable[[Line], Sequence[Priced]]:
    """`bars_of`, each line asked of it once while `room` bars are left to hold it; a line the
    store never held is remembered too."""
    held: dict[Line, Sequence[Priced] | history_bars.NeverHeld] = {}

    def read(line: Line) -> Sequence[Priced]:
        if (got := held.get(line)) is None:
            try:
                got = bars_of(line)
            except history_bars.NeverHeld as lacked:
                held[line] = got = lacked
            else:
                if len(got) <= room[0]:
                    held[line] = got
                    room[0] -= len(got)
        if isinstance(got, history_bars.NeverHeld):
            raise history_bars.NeverHeld(*got.args)
        return got

    return read


def _wide(
    ranges: Mapping[str, Sequence[tuple[int, ...]]],
    lines: Sequence[Line],
    frames: Mapping[str, Callable[[Line], Sequence[Priced]]],
    folder: Path,
    most: int,
    wide: int,
    late: Callable[[int], bool],
) -> tuple[int, str]:
    """(settings tried, the day line) of the wide pass: `wide` spread settings on every line."""
    reached, left = 0, most

    def over(now: int) -> bool:
        return late(most - left + now)

    for line in lines:
        every = 1
        for family, settings in ranges.items():
            for suffix, frame in frames.items():
                spread, one = _spread(settings, wide), (line,)
                spent, done, _ = _day(
                    family, spread, one, frame, folder, left, suffix=suffix, late=over
                )
                every = min(every, done)
                left -= spent
        reached += every
    said = f", {len(frames)} time frames" if len(frames) > 1 else ""
    return most - left, (
        f"wide pass: {len(ranges)} families, {reached} of {len(lines)} lines{said}"
    )


def tries(folder: Path) -> int:
    """RB-827: every try the folder's files hold, each setting under each stop, on every line of
    every family, counted once; the number the ladder's luck rung reads."""
    total = 0
    for file in (*folder.glob("*.jsonl"), *folder.glob(f"{ASIDE}/*.jsonl")):
        if notes := _notes(file, older=True):
            total += next(iter(notes.values())).tries
            continue
        kept = grid_search.whole_lines(file)
        next(kept, None)
        total += sum(len(json.loads(text)) for text in kept)
    return total


def _set_aside(file: Path, family: str, bars: Sequence[Priced]) -> None:
    """A file written for other bars (a price since mended) is copied, with its note, into the
    folder's `stale`, where only `tries` reads it, and started again under its own name. Copied,
    not moved: a reader holding it cannot refuse that."""
    if not file.is_file() or (first := next(grid_search.whole_lines(file), None)) is None:
        return  # nothing whole to set aside: the search writes its head again, or refuses
    head = json.loads(first)
    key = f"{family} {hashlib.sha256(repr(tuple(bars)).encode()).hexdigest()}"
    if head == key:  # the head `grid_search.search` wants
        return
    aside = file.parent / ASIDE / f"{file.stem}-{head.rsplit(' ', 1)[-1][:12]}.jsonl"
    while (
        aside.exists()
    ):  # the same prices back and gone again: an earlier one is never written over
        aside = aside.with_stem(f"{aside.stem}-again")
    aside.parent.mkdir(exist_ok=True)
    shutil.copyfile(file, aside)
    if (note := file.with_suffix(".note")).is_file():
        shutil.copyfile(note, aside.with_suffix(".note"))
        note.write_text("{}", encoding="utf-8")
    file.write_text(json.dumps(key) + "\n", encoding="utf-8")
    sys.stdout.write(f"{file.name}: its prices have changed; kept in {ASIDE}, searched again\n")


def _spread(settings: Sequence[tuple[int, ...]], count: int) -> Sequence[tuple[int, ...]]:
    """`count` settings spaced across the range, its first and its last among them."""
    if count >= len(settings):
        return settings
    if count == 1:
        return settings[:1]
    last = len(settings) - 1
    return tuple(settings[round(i * last / (count - 1))] for i in range(count))


def close(
    settings: Sequence[tuple[int, ...]], count: int, rows: Sequence[grid_search.Row]
) -> tuple[tuple[int, ...], ...]:
    """The closer look after a spaced one of `count`: the unlooked settings lying between two
    neighbouring spaced settings that both earned above nothing after costs under some stop."""
    spaced = _spread(settings, count)
    earned = {r.setting for r in rows if r.yearly is not None and r.yearly > 0}
    at = {s: i for i, s in enumerate(settings)}
    chosen: set[tuple[int, ...]] = set()
    for low, high in zip(spaced, spaced[1:], strict=False):
        if low in earned and high in earned:
            chosen.update(settings[at[low] + 1 : at[high]])
    return tuple(s for s in settings if s in chosen)


def _todo(
    settings: Sequence[tuple[int, ...]], wide: int, file: Path, family: str, bars: Sequence[Priced]
) -> Sequence[tuple[int, ...]]:
    """What a line looks at: all of `settings`, or the spaced ones and the close ones, its file
    of other prices set aside first."""
    _set_aside(file, family, bars)
    if wide <= 0:
        return settings
    rows = grid_search.search(family, bars, (), file, 0).rows if file.is_file() else ()
    return (*_spread(settings, wide), *close(settings, wide, rows))


def _day(
    family: str,
    settings: Sequence[tuple[int, ...]],
    lines: Sequence[Line],
    bars_of: Callable[[Line], Sequence[Priced]],
    folder: Path,
    most: int,
    close_of: int = 0,
    suffix: str = "",
    late: Callable[[int], bool] = lambda _: False,
) -> tuple[int, int, str]:
    """(settings tried now, lines done, the day line) of one family."""
    tried_now, tried, done, total, sampled, gaining = 0, 0, 0, 0, 0, 0
    passed: list[str] = []
    started = time.monotonic()
    stopped = ""
    for opened, line in enumerate(lines):
        if late(tried_now):
            unopened = len(lines) - opened
            total += unopened * len(settings)
            stopped = f"; stopped after 5 minutes, {unopened} lines not opened"
            break
        file = folder / f"{family}-{line.venue}-{line.symbol}{suffix}.jsonl"
        if most - tried_now <= 0 and not file.is_file():
            total += len(settings)
            continue
        bars, why = _bars(bars_of, line)
        if not bars:
            passed.append(f"; passed over {line.symbol}: {why}")
            continue
        look = (family, settings, close_of, tuple(bars))
        now, note = _line(file, look, line, tried_now, most)
        tried_now += now
        tried += note.held
        gaining += note.found
        total += len(settings)
        done += note.full
        sampled += note.sampled
    kept = f"; {sampled} lines sampled, never called full" if sampled else ""
    hours = _hours(total - tried, tried_now, started)
    return (
        tried_now,
        done,
        (
            f"{family}: {done} of {len(lines)} lines done, {tried} settings tried, "
            f"{total - tried} left, {gaining} lines with a setting earning "
            "above nothing after costs, "
            f"{hours} hours left at this speed{kept}{''.join(passed)}{stopped}"
        ),
    )


def _line(
    file: Path,
    look: tuple[str, Sequence[tuple[int, ...]], int, tuple[Priced, ...]],
    line: Line,
    spent: int,
    most: int,
) -> tuple[int, Note]:
    """(settings tried now, the line's note) of one asking: the kept note, or the line searched."""
    family, settings, close_of, bars = look
    asked = hashlib.sha256(repr(look).encode()).hexdigest()
    if (note := _notes(file).get(asked)) is not None:
        return 0, note
    todo = _todo(settings, close_of, file, family, bars)
    now, held, rows, found = _kept(file, spent, most, family, line, todo, bars)
    full = held == len(settings)
    note = Note(held, full, held == len(todo) and not full, rows, file.stat().st_size, found)
    if held == len(todo):
        _write_note(file, asked, note)
    return now, note


def _hours(left: int, tried_now: int, started: float) -> str:
    """The hours left at the speed this call ran; "not known" where it tried nothing."""
    if not tried_now:
        return "not known"
    return f"{left * max(time.monotonic() - started, 1e-9) / tried_now / 3600:.1f}"


def _bars(bars_of: Callable[[Line], Sequence[Priced]], line: Line) -> tuple[Sequence[Priced], str]:
    """The line's bars and, where it has none to search, why. Only the store's "never held" is
    taken (RB-1069); any other fault stops the grind."""
    try:
        return bars_of(line), "no prices before the seal"
    except history_bars.NeverHeld:
        return (), "the store holds no daily bars"


def _kept(
    file: Path,
    spent: int,
    most: int,
    family: str,
    line: Line,
    settings: Sequence[tuple[int, ...]],
    bars: Sequence[Priced],
) -> tuple[int, int, int, bool]:
    """(settings tried by this call, settings held, rows held, a find) for one line."""
    held = _held(file, family, bars)
    room = max(most - spent, 0)
    found = grid_search.search(family, bars, settings, file, room)
    if daily := [b for b in bars if isinstance(b, Bar)]:  # the page's hours are not told yet
        words = ticker_page.page(family, line.symbol, ticker_page.best(found, daily, 3))
        file.with_suffix(".txt").write_text(words + "\n", encoding="utf-8")
    now = found.tried // len(STOP_BLOCKS) - held
    have = {r.setting for r in found.rows}  # the file may hold settings not asked
    return (
        now,
        sum(s in have for s in settings),
        found.tried,
        any((r.yearly or 0) > 0 for r in found.rows),
    )


def _notes(file: Path, older: bool = False) -> dict[str, Note]:
    """The line's notes still true of its file, each by its asking; none where either is missing.

    A note of five figures (written before finds were counted) is taken only `older`: it answers
    the count of tries, but cannot say whether there was a find, so a day never rests on it."""
    note = file.with_suffix(".note")
    if not (file.is_file() and note.is_file()):
        return {}
    size = file.stat().st_size
    read = json.loads(note.read_text(encoding="utf-8"))  # bounded: askings at one size
    return {
        k: n
        for k, v in read.items()
        if len(v) == 6 or (older and len(v) == 5)
        if (n := Note(*v, *([False] * (6 - len(v))))).size == size
    }


def _write_note(file: Path, asked: str, note: Note) -> None:
    """Keep `note` for `asked` beside the line's file, dropping notes of an older size."""
    notes = {**_notes(file), asked: note}
    file.with_suffix(".note").write_text(json.dumps(notes), encoding="utf-8")


def _held(file: Path, family: str, bars: Sequence[Priced]) -> int:
    """How many settings the line's file holds before this call: none where it has no file."""
    if not file.is_file():
        return 0
    return grid_search.search(family, bars, (), file, 0).tried // len(STOP_BLOCKS)


def _sealed(read: Callable[[Line], Sequence[object]]) -> Callable[[Line], Sequence[Priced]]:
    """A frame's reader held to the sealed year: its bars up to `SEALED_TO`, no later."""

    def sealed(line: Line) -> Sequence[Priced]:
        return [
            b
            for b in read(line)
            if isinstance(b, Timed) and grid_search.day_of(b) <= history_bars.SEALED_TO
        ]

    return sealed


def main(argv: Sequence[str], env: Mapping[str, str]) -> int:
    """`python -m lab.grind 500 [family ...]`: 500 settings this call in all, by wave; then what
    is kept is judged for the ladder's waiting list."""
    known_answers.quiet()
    most, named = int(argv[0]), argv[1:]
    home = Path(env["KESTREL2_DATA"])
    card_london.keep(home)
    daily = history_bars.Daily(history_bars.database(home), sealed=True)
    folder = home / "grind"
    folder.mkdir(exist_ok=True)
    ranges = {f: search_waves.settings(f) for f in named or search_waves.GRIDS}
    frames = {n: _sealed(history_bars.reader(home, n)) for n in FRAMES}
    sys.stdout.write(
        walk(
            ranges,
            order(universe.UNIVERSE),
            daily,
            folder,
            most,
            frames_of=frames,
            seconds=GRIND_STRETCH,
        )
        + "\n"
    )
    return grid_queue.main((), env)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], os.environ))
