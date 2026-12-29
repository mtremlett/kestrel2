"""accounts - A COMPANY'S OWN FIGURES AS FILED WITH THE REGULATOR (RB-1087), read by the day
each was filed, from the listed free service's as-reported answer. A
figure is known only from the day after it was filed (the hour is not told), and a later
restatement is never seen before its own filing day. Bytes in, figures out: no network. A figure
with no filing day, filed before its period ended, or with a value that is no number is refused by
its name."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation


@dataclass(frozen=True)
class Figure:
    """One figure of one company for one period, as filed on one day."""

    company: int
    entity: str
    name: str
    unit: str
    start: date
    end: date
    filed: date
    value: Decimal


def _figure(company: int, entity: str, name: str, unit: str, row: dict[str, object]) -> Figure:
    """One row into a figure, or a ValueError naming the figure."""
    try:
        end = date.fromisoformat(str(row["end"]))
        start = date.fromisoformat(str(row.get("start", row["end"])))
        filed = date.fromisoformat(str(row["filed"]))
        value = Decimal(str(row["val"]))
    except (KeyError, ValueError, InvalidOperation) as error:
        raise ValueError(f"figure {name} of company {company} is unreadable: {error!r}") from error
    if not value.is_finite():
        raise ValueError(f"figure {name} of company {company} has no number: {value}")
    if filed < end:
        raise ValueError(f"figure {name} of company {company} was filed {filed}, before {end}")
    return Figure(company, entity, name, unit, start, end, filed, value)


def read_reported(page: bytes) -> list[Figure]:
    """Every figure of one company's filings as reported, as the listed free service gives them.
    A balance figure stands on its last day alone; the regulator's own names lose their prefix."""
    body = json.loads(page)
    company, symbol = int(body["cik"]), str(body.get("symbol", ""))
    figures = []
    for filing in body["data"]:
        start, end, filed = (
            str(filing.get(key))[:10] for key in ("startDate", "endDate", "filedDate")
        )
        for section, rows in filing["report"].items():
            for row in rows:
                name = str(row["concept"]).removeprefix("us-gaap_").removeprefix("us-gaap:")
                dated = {"end": end, "filed": filed, "val": row.get("value")}
                if section != "bs":
                    dated["start"] = start
                figures.append(_figure(company, symbol, name, str(row["unit"]), dated))
    return figures


def known(figures: list[Figure], name: str, day: date) -> list[Figure]:
    """For each period of a name, the figure filed last before that day (one filed on it is not)."""
    latest: dict[tuple[str, date, date], Figure] = {}
    for figure in sorted(figures, key=lambda f: f.filed):
        if figure.name == name and figure.filed < day:
            latest[(figure.unit, figure.start, figure.end)] = figure
    return sorted(latest.values(), key=lambda f: (f.end, f.start, f.unit))
