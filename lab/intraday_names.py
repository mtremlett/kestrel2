"""intraday_names - THE NAMES OF THE INTRADAY RULES, where a cell may read them without a cycle:
`lab.intraday` imports the cell, so the cell cannot import its rules. A cell takes one of these
names on a span that is not daily, and only there."""

INTRADAY_NAMES = ("opening_range_breakout", "intraday_mean_reversion", "morning_mend")
