"""Where each of the eight was tested by its author, so a port is reproduced there first."""

from lab.judge_sources import SOURCE_OF


def test_each_of_the_eight_names_the_years_and_series_its_author_tested_it_on() -> None:
    """RB-741: a port is reproduced on its author's own series and years before it is judged."""
    assert len(SOURCE_OF) == 8
    for name, source in SOURCE_OF.items():
        first, last = source.authors_years
        assert 1800 < first < last <= source.year, f"{name}: {first} to {last}"
        assert source.authors_series.strip(), f"{name}: no series named"
        assert source.authors_place.strip(), f"{name}: no page, table or section named"
    assert SOURCE_OF["turn of the month"].authors_years[1] <= 1988
