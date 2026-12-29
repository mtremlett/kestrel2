"""EVERY DESK CARD IS A FILE WITH FULL METADATA (O909, the operator, 29 Dec; RB-1199). An open box
of the plan lives in its own file, docs/cards/<lane>-lane/, and its id note says its row, priority,
risk, size and start model. The boxes open when this guard was written are listed below until they
are moved and filled; the list only shrinks, so never add to it."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from lab.plan_cards import CARDS, rendered
from lab.progress import boxes

ROOT = Path(__file__).resolve().parents[2]
FIELDS = {
    "row": r"RB-\d+|none",
    "priority": "urgent|normal",
    "risk": "money|guard|code|docs",
    "size": "S|M|L",
    "model": "opus|sonnet",
}
#: open on 29 December, before cards were filed with their fields
BEFORE = {
    "data-archive-fill-keeps-the-brokers-reason",
    "data-audit-names-a-day-double-both-its-neighbours",
    "data-audit-names-a-free-day-the-broker-never-refused",
    "data-board-funds-half-spreads-measured-over-thirteen-weeks",
    "data-broker-unit-looked-up-for-every-line-asked",
    "data-four-funds-the-kaufman-sheets-read-are-polled",
    "data-stale-word-in-a-file-that-loads-nothing",
    "data-store-batch-goes-on-when-its-hole-search-runs-out",
    "data-withdrawal-moved-to-its-own-part",
    "data-withdrawn-day-stays-withdrawn-when-the-archive-repeats-it",
    "grid-combination-search-says-what-holding-gained",
    "grid-daily-line-never-calls-a-bare-gain-a-find",
    "grid-kept-results-judged-in-the-waves-order",
    "grid-row-may-hold-london-funds",
    "grid-row-pick-passes-over-its-best",
    "money-an-order-can-be-marked-to-fill-at-the-close",
    "money-close-buyers-ticket-sent-for-the-close",
    "money-days-buys-ask-the-restart-rule-in-either-market",
    "money-five-buys-keep-their-shares-and-first-stop",
    "money-four-line-holding-is-bought-in-full",
    "money-four-line-holdings-orders-are-known-by-their-word",
    "money-four-line-month-end-reset",
    "money-london-round-reads-the-balanced-switch",
    "money-no-buy-takes-the-cost-held-past-the-pot",
    "money-no-rule-buys-a-twin-of-a-holdings-line",
    "money-one-send-refuses-a-lines-fourth-buy-of-the-day",
    "money-paper-holds-twenty-lines-and-ten-trials",
    "money-round-orders-message-says-each-refusal-once",
    "money-scene-seven-costs-outside-the-five",
    "money-t212-no-order-on-a-trade-over-five-minutes-old",
    "money-t212-one-lift-rule-for-plan-and-watch",
    "money-t212-readings-of-a-look-are-one-message",
    "money-t212-take-profit-names-the-price-that-reached-it",
    "money-thin-buys-of-a-round-in-one-message",
    "money-tickets-buys-wait-for-the-restart-rule",
    "money-weeks-blocked-list-told-once-a-week",
    "paper-desk-capital-and-folders-in-a-file-that-loads-nothing",
    "paper-london-leftover-stop-leaves-new-york-test-running",
    "paper-order-test-closing-sale-tried-once-more",
    "paper-order-test-starts-under-its-own-name",
    "paper-order-tests-name-kinds-of-line-untried",
    "paper-rehearsal-leaves-out-old-fills",
    "paper-soak-never-draws-the-holdings-four-lines",
    "rungs-a-gate-reads-the-pots-kept-verdict",
    "rungs-answers-told-before-and-after-costs",
    "rungs-authors-figure-signals-read-from-another-line",
    "rungs-board-counts-the-tries-once-a-run",
    "rungs-bull-failure-then-bear-failure-row",
    "rungs-cost-line-kept-at-another-size-written-again",
    "rungs-every-answer-tells-its-gain-before-and-after-costs",
    "rungs-first-close-under-the-weeks-paid-price-rows",
    "rungs-four-line-replay-sized-as-paper-buys",
    "rungs-gate-reads-the-frozen-pots-kept-verdict",
    "rungs-gate-reads-the-range-written-before-the-sixty",
    "rungs-golden-cross-held-to-hills-printed-figure",
    "rungs-luk-cluster-of-averages-row",
    "rungs-luk-pullback-to-the-nine-and-twenty-one-day-average-rows",
    "rungs-middle-three-sectors-row",
    "rungs-old-answers-from-the-mix-told-as-unproven",
    "rungs-predicted-range-written-before-the-sixty-days",
    "rungs-rule-sheets-say-fill-time-and-printed-results",
    "rungs-spy-sold-a-fifth-off-its-high-bought-back-over-the-200-day-row",
    "rungs-spy-trend-over-the-200-day-and-weak-mondays-under-it-row",
    "rungs-three-slowing-falls-under-the-200-day-average-row",
    "rungs-video-alphatrend-chandelier-and-tracker-rows",
    "rungs-video-ultimate-rsi-and-kernel-rows",
    "rungs-video-zero-lag-hull-and-alligator-rows",
}
#: open boxes of 29 December with no id (the gates' prose); never raise it
NO_ID_BEFORE = 5


def _lacks(box: str) -> list[str]:
    """The fields a box's id note does not say, or says as none of their words."""
    note = re.search(r"\{id:[^{}]*\}", box)
    said = dict(re.findall(r"[{;]\s*([a-z]+):\s*([^;{}]*?)\s*(?=[;}])", note[0] if note else ""))
    return [k for k, words in FIELDS.items() if not re.fullmatch(words, said.get(k, ""))]


def _faults(plan: str, filed: list[str]) -> dict[str, str]:
    """Each open box not listed in BEFORE that has no file of its own or lacks a field."""
    wrong = dict[str, str]()
    for b in boxes(plan):
        key = b.key.removeprefix("id:")
        if b.ticked or key in BEFORE or not b.key.startswith("id:"):
            continue
        own = next((t for t in filed if re.search(rf"\{{id:\s*{re.escape(key)};", t)), None)
        if own is None:
            wrong[key] = f"written in the plan itself, not in {CARDS}/<lane>-lane/"
        elif lacks := _lacks(own):
            wrong[key] = f"its id note lacks {', '.join(lacks)}"
    nameless = [b for b in boxes(plan) if not b.ticked and not b.key.startswith("id:")]
    if len(nameless) > NO_ID_BEFORE:
        wrong["no id"] = f"{len(nameless)} open boxes have no id note, {NO_ID_BEFORE} at most"
    return wrong


def test_every_new_open_card_is_a_file_with_its_fields() -> None:
    filed = [f.read_text(encoding="utf-8") for f in (ROOT / CARDS).glob("*-lane/*.md")]
    assert _faults(rendered(ROOT), filed) == {}


FULL = "{id: data-x; files: a.py; row: RB-1; priority: normal; risk: code; size: S; model: opus}"


@pytest.mark.parametrize("field", [None, *FIELDS])
def test_a_planted_card_missing_a_field_is_red(field: str | None) -> None:
    note = re.sub(rf"; {field}: [^;}}]+", "", FULL) if field else FULL
    box = f"- [ ] X\n      {note}\n"
    plan = "### The data lane's book\n" + box
    assert bool(_faults(plan, [box])) is bool(field)
    assert _faults(plan, []), "a new box with no file of its own is red"
    bare = "- [ ] no id note at all\n" * (NO_ID_BEFORE + 1)
    assert _faults("### The data lane's book\n" + bare, []), "a card with no id note is red"
