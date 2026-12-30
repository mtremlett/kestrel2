"""command_names - THE DESK COMMAND'S THREE SHARED NAMES, set once in a file that loads nothing
of the desk or the lab: the paper desk's capital, its records folder and the pre-flight's record.
desk/command.py gives the very same objects under the same names, so a search or a table that
wants the capital alone reads this file and not the whole command."""

from decimal import Decimal

ROOT = "desk"  #: the folder the desk keeps its records in, inside the data home
CAPITAL = Decimal(234_000)  #: the paper desk's one capital, in pounds, until he rules another
PREFLIGHTS = "preflight.record"  #: every pre-flight's line, one a row, only ever added to
