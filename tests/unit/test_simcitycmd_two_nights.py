"""SimCity's command takes its two nights and nothing else."""

from __future__ import annotations

import pytest

from desk import simcitycmd


@pytest.mark.parametrize("gone", ["--soak", "--more"])
def test_simcity_takes_the_short_night_and_the_full_night_alone(gone: str) -> None:
    """A run of fresh seeds is refused by the usage before the data folder is looked at."""
    with pytest.raises(SystemExit) as refused:
        simcitycmd.main([gone], {"KESTREL2_DATA": "no-whole-path"})
    assert str(refused.value) == simcitycmd.USAGE == "python -m desk.simcity [--full]"
