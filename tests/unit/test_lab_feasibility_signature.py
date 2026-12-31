"""RB-1177: the A-GATE's sixth demand reads his own dated words, which the desk never writes."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from lab import feasibility

ROOT = Path(__file__).resolve().parents[2]
TODAY = date(2027, 5, 10)
NAME = "a_gate_signature.txt"
WORDS = "I have read the six and I sign"


def _gate(data: Path, record: bytes | None) -> feasibility.Gate:
    data.mkdir(exist_ok=True)
    if record is not None:
        (data / NAME).write_bytes(record)
    return feasibility.gate_now(data, TODAY)


@pytest.mark.parametrize(
    ("broken", "said"),
    [
        (None, "no record"),
        (b"", "empty"),
        (b"2027-05-09\n", "no words"),
        (f"2027-05-11 {WORDS}\n".encode(), "still to come"),
        (f"{WORDS}\n".encode(), "not a day and his words"),
        (f"2027-05-08 {WORDS}\n2027-05-09 {WORDS}\n".encode(), "2 lines"),
        (f"2027-05-09 {WORDS}\n".encode("utf-16"), "not UTF-8"),
    ],
)
def test_no_broken_record_is_his_signature(tmp_path: Path, broken: bytes | None, said: str) -> None:
    sixth = _gate(tmp_path / "data", broken).criteria[-1]
    assert not sixth.met and said in sixth.why and "only he" in sixth.why, sixth.why


def test_criterion_six_is_met_only_by_his_recorded_signature(tmp_path: Path) -> None:
    without = _gate(tmp_path / "without", None)
    signed = _gate(tmp_path / "signed", f"2027-05-10 {WORDS}\r\n".encode("utf-8-sig"))
    sixth = signed.criteria[-1]
    assert sixth.met, f"his dated words are on record: {sixth.why}"
    assert "2027-05-10" in sixth.why and WORDS in sixth.why
    assert signed.met == without.met + 1, "his signature meets its own demand alone"
    assert signed.criteria[:-1] == without.criteria[:-1]
    assert not (tmp_path / "without" / NAME).exists(), "asking never signs for him"
    modules = [path for part in ("desk", "lab") for path in (ROOT / part).rglob("*.py")]
    named = [path for path in modules if NAME in path.read_text(encoding="utf-8")]
    assert [path.name for path in named] == ["feasibility.py"], "one module knows the file"
