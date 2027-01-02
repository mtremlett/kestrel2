"""The keeper's word for a store not fresh, and the one-day step; it loads nothing of the desk."""

from datetime import date, timedelta

DAY = timedelta(days=1)


class Stale(LookupError):
    """The daily store lacks what was asked: a venue never refreshed, or a session since."""

    def __init__(self, words: str, missing: tuple[date, ...] = ()) -> None:
        super().__init__(words)
        self.missing = missing  #: the venue's sessions since its last ready; none if not a session
