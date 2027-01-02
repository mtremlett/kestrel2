"""A strategy's last year opened and answered in a test's own folder, no price read."""

from datetime import UTC, datetime
from pathlib import Path

from lab import judge_counted, judge_trial

AT = datetime(2026, 12, 22, tzinfo=UTC)


def answered(data: Path, name: str, said: str = "passed") -> None:
    """A ladder counted, the opening as `open_last_year` writes it, then the answer the run gave."""
    if not judge_counted.standing(data).proven:
        judge_counted.keep(data, judge_counted.mark(), {}, (), AT)
    if not judge_counted.standing(data).validated:  #: RB-1270: a whole run of the attacks beside it
        judge_counted.attacked(data, (), AT)
    path = judge_trial._opening(data, name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{}\n", encoding="utf-8")
    judge_trial.answer_last_year(data, name, said, AT)
