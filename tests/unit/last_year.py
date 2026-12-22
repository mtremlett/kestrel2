"""A strategy's last year opened and answered in a test's own folder, no price read."""

from datetime import UTC, datetime
from pathlib import Path

from lab import judge_trial

AT = datetime(2026, 12, 22, tzinfo=UTC)


def answered(data: Path, name: str, said: str = "passed") -> None:
    """The opening as `open_last_year` writes it, then the answer the run gave."""
    path = judge_trial._opening(data, name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{}\n", encoding="utf-8")
    judge_trial.answer_last_year(data, name, said, AT)
