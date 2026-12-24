"""The store fill beside a broker gone blind: three pages unanswered and it asks no more."""

from __future__ import annotations

from pathlib import Path

import pytest
from test_store_fill import Rig

from desk import backfill, store_fill
from desk.store import Refused


@pytest.fixture
def rig(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Rig:
    """The store fill's own rig, its daily sources and held depth out of reach as there."""
    gives_none = lambda _line, _day: Refused("not reached")  # noqa: E731
    monkeypatch.setattr(backfill, "_broker", lambda _home, _now: gives_none)
    monkeypatch.setattr(backfill, "_archive", gives_none)
    monkeypatch.setattr(store_fill, "firsts", lambda _home: {})
    (tmp_path / "rig").mkdir()
    made = Rig(tmp_path / "rig")
    made.plant()
    return made


def test_a_broker_that_answers_none_of_a_batchs_first_three_pages_is_said_blind_and_asked_no_more(
    rig: Rig, tmp_path: Path
) -> None:
    """22 Dec 23:17 to 09:10: the broker's history gave no bars and the fill still asked five
    batches of 1,200 pages (root-blocker row 613). Three pages left unanswered, with none answered
    before them, end the batch as BLIND; a broker that answers is asked every page as before."""
    rig.pages = 3  # six owed spans, three pages each: eighteen pages planned
    rig.answer = lambda _ask: Refused("no answer in 120 s")
    said = rig.run()
    row = rig.rows[-1]
    assert row["pages"] == 18 and len(rig.asked) == 3 and row["silent"] == 3, rig.asked
    assert "BLIND" in row["ended"] and "3" in row["ended"], row["ended"]
    assert "BLIND" in said, said
    (tmp_path / "answering").mkdir()
    well = Rig(tmp_path / "answering")
    well.plant()
    well.pages = 3
    well.run()
    assert len(well.asked) == 18 and "BLIND" not in well.rows[-1]["ended"], well.asked


def test_the_pass_after_a_blind_one_asks_one_page_first_and_goes_on_only_if_it_is_answered(
    rig: Rig,
) -> None:
    """22 Dec 23:17 to 09:10: the broker's history stayed silent for hours and each new pass met
    it afresh (root-blocker row 613). Once a batch has said the broker BLIND, the next asks one
    page first: unanswered, it asks no more and says the broker still BLIND; answered, the batch
    goes on with every page, and the pass after that asks as a sighted one."""
    rig.pages = 3  # six owed spans, three pages each: eighteen pages planned
    rig.answer = lambda _ask: Refused("no answer in 120 s")
    rig.run()
    assert "BLIND" in rig.rows[-1]["ended"], rig.rows[-1]
    said = rig.run()
    assert len(rig.asked) == 1 and rig.rows[-1]["silent"] == 1, rig.asked
    assert "BLIND" in rig.rows[-1]["ended"] and "BLIND" in said, said
    rig.answer = rig.broker
    rig.run()
    assert len(rig.asked) == 18 and "BLIND" not in rig.rows[-1]["ended"], rig.asked
