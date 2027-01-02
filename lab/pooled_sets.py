"""The settings each family's pooled search tries, written before any run (RB-858).

A family's set is chosen here, never as a run goes; `POOLED_MARKS` seals each set, and `chosen`
refuses a set that no longer matches its mark, or a family the rule book does not know."""

from __future__ import annotations

import hashlib
from decimal import Decimal

POOLED_PER_FAMILY = 20  #: the most settings a family may hold

Setting = tuple[int | Decimal, ...]

# One string a family: settings split by spaces, values by commas, a "d" marks a Decimal.
_WRITTEN = {
    "donchian_channel_breakout": (
        "10,10 10,20 10,40 10,80 20,10 20,20 20,40 20,80 40,10 40,20 40,40 40,80"
    ),
    "connors_three_day_high_low": ("2,3 2,5 2,8 3,3 3,5 3,8 4,3 4,5 4,8"),
    "connors_double_7": ("5,5 5,7 5,10 7,5 7,7 7,10 10,5 10,7 10,10"),
    "williams_r": ("5,5 5,10 5,15 10,5 10,10 10,15 15,5 15,10 15,15"),
    "donchian_fade_chop": ("10,10 10,20 10,40 20,10 20,20 20,40 40,10 40,20 40,40"),
    "weekly_reversal_jegadeesh": ("3,3 3,5 3,10 5,3 5,5 5,10 10,3 10,5 10,10"),
    "clenow_momentum": ("60,50 60,100 60,200 90,50 90,100 90,200 120,50 120,100 120,200"),
    "weinstein_stage": ("3 5 10"),
    "keltner_channel_trend": ("5,5 5,10 5,20 10,5 10,10 10,20 20,5 20,10 20,20"),
    "connors_rsi2": ("5,3 5,5 5,8 10,3 10,5 10,8 15,3 15,5 15,8"),
    "connors_percent_b": (
        "10,2,70 10,2,80 10,2,90 10,3,80 10,3,90 10,4,70 10,4,90 20,2,70 20,2,80 20,3,70 "
        "20,3,80 20,3,90 20,4,80 20,4,90 30,2,70 30,2,90 30,3,70 30,3,80 30,4,70 30,4,80"
    ),
    "faber_tactical": ("8 10 12"),
    "kell_breakout": ("10,5 10,10 10,20 20,5 20,10 20,20 40,5 40,10 40,20"),
    "bollinger_squeeze": ("63,10 63,20 63,40 126,10 126,20 126,40 252,10 252,20 252,40"),
    "dual_momentum": ("9 12 15"),
    "dan_zanger_breakout": ("125,5 125,10 125,20 150,5 150,10 150,20 200,5 200,10 200,20"),
    "minervini_breakout": ("10,40 10,50 10,60 15,40 15,50 15,60 20,40 20,50 20,60"),
    "raschke_swing": ("10,2 10,4 10,6 20,2 20,4 20,6 40,2 40,4 40,6"),
    "demark_sequential": ("7 9 11"),
    "darvas_box": ("2 3 4"),
    "mansfield_rs_momentum": ("130 260 390"),
    "zweig_breadth_thrust": ("115 230 345"),
    "ema_cross": (
        "5,25 5,65 5,125 5,185 25,65 25,105 25,165 45,65 45,125 45,165 65,85 65,145 65,205 "
        "85,125 85,185 105,145 105,205 125,165 145,165 165,185"
    ),
    "triple_ema_stack": (
        "5,25,45 5,25,205 5,45,205 5,85,105 5,105,185 5,145,205 25,45,145 25,65,165 "
        "25,105,125 25,125,205 45,65,105 45,85,145 45,125,145 45,165,205 65,105,125 "
        "65,125,205 85,105,165 85,145,185 105,125,205 125,145,185"
    ),
    "price_vs_ema_vs_time": ("5 25 45 65 85 105 125 145 165 185 205"),
    "ema_pullback_reclaim": (
        "45,5,7,55 45,5,21,55 85,5,14,62 85,45,7,69 125,5,7,55 125,5,21,55 125,45,14,62 "
        "125,85,7,69 165,5,7,55 165,5,21,55 165,45,14,62 165,85,7,69 165,125,7,55 "
        "165,125,21,55 205,5,14,62 205,45,7,69 205,85,7,55 205,85,21,55 205,125,14,62 "
        "205,165,7,69"
    ),
    "rsi_trend_50": (
        "7,5 7,25 7,65 7,85 7,125 7,165 7,185 14,5 14,45 14,65 14,105 14,145 14,165 14,205 "
        "21,25 21,45 21,85 21,125 21,145 21,185"
    ),
    "rsi_momentum_ema": (
        "45,65,5,45 45,65,45,125 45,65,125,205 45,73,45,85 45,73,125,165 45,81,5,165 "
        "45,81,85,165 51,65,5,125 51,65,85,125 51,73,5,45 51,73,45,165 51,73,165,205 "
        "51,81,45,125 51,81,125,165 57,65,5,205 57,65,85,205 57,73,5,165 57,73,85,125 "
        "57,81,5,85 57,81,45,205"
    ),
    "donchian_breakout": (
        "10,8,5 10,8,105 10,8,205 10,44,105 10,44,205 10,80,5 10,80,205 45,8,5 45,8,105 "
        "45,44,5 45,44,105 45,44,205 45,80,105 45,80,205 80,8,5 80,8,205 80,44,5 80,44,105 "
        "80,80,5 80,80,105"
    ),
    "keltner_breakout": ("5,1.5d 5,2d 5,2.5d 103,1.5d 103,2d 103,2.5d 201,1.5d 201,2d 201,2.5d"),
    "bb_squeeze_breakout": ("10,1.5d 10,2d 10,2.5d 25,1.5d 25,2d 25,2.5d 40,1.5d 40,2d 40,2.5d"),
    "super_trend": ("7,2d 7,2.5d 7,3d 14,2d 14,2.5d 14,3d 21,2d 21,2.5d 21,3d"),
    "macd_zero_cross": ("5,20 5,40 5,60 9,20 9,40 9,60 12,20 12,40 12,60"),
    "macd_signal_cross": ("5,20,5,5 5,40,9,53 9,25,7,101 9,50,12,149 12,30,5,201 12,60,12,201"),
    "cci_mean_revert": ("100,50 100,75 100,100 125,50 125,75 125,100 150,50 150,75 150,100"),
    "cci_trend": ("5,50 5,75 5,100 103,50 103,75 103,100 201,50 201,75 201,100"),
    "ema_distance_revert": ("5,0.5d 5,1d 5,1.5d 103,0.5d 103,1d 103,1.5d 201,0.5d 201,1d 201,1.5d"),
    "rsi_mean_revert": ("20,65 20,72 20,80 27,65 27,72 27,80 35,65 35,72 35,80"),
    "avwap_mean_revert_week": ("0.2d 1d 2d"),
    "avwap_mean_revert_low": ("5,0.2d 5,1d 5,2d 20,0.2d 20,1d 20,2d 40,0.2d 40,1d 40,2d"),
    "avwap_mean_revert_high": ("5,0.2d 5,1d 5,2d 20,0.2d 20,1d 20,2d 40,0.2d 40,1d 40,2d"),
    "obv": ("2 5 10 20 50 100 250"),
    "rel_volume_breakout": (
        "5,12,5 5,21,30 10,15,20 10,30,60 20,18,10 20,24,40 30,12,50 30,27,25 50,21,15 50,30,60"
    ),
    "roc": ("5,0 5,10 20,0 20,10 20,20 60,5 60,15 120,0 120,10 250,20"),
    "ichimoku": (
        "3,10,20 3,28,60 6,16,40 9,34,80 9,52,100 12,40,120 "
        "15,58,150 18,70,160 24,94,200 30,100,200"
    ),
    "parabolic_sar": ("1,10 1,30 2,20 5,10 5,30 10,20 10,50 20,20 20,50"),
    "z_score_mean_revert": (
        "20,5,0 20,15,5 40,10,0 40,20,5 60,10,5 60,25,0 90,15,0 90,25,5 120,5,5 120,20,0"
    ),
    "rsi_range_grid": (
        "5,10,60 5,30,90 14,20,70 14,30,80 25,10,80 25,40,60 40,5,90 40,25,70 55,15,75 55,35,85"
    ),
    "stoch_rsi_revert": ("7,10,70 7,30,90 14,10,80 14,20,70 14,30,90 21,10,90 21,20,80 21,30,70"),
    "stoch_rsi_two_lengths": (
        "7,10,70,14 7,30,90,21 14,10,80,7 14,20,70,21 14,30,90,7 21,10,90,14 21,20,80,7 "
        "21,30,70,14"
    ),
    "mfi_revert": ("7,20,60 7,40,80 14,20,80 14,30,70 14,40,60 21,20,70 21,30,60 21,40,80"),
    "bbands_ema_revert": (
        "10,15,20 10,17,100 10,20,201 20,15,100 20,17,201 20,20,50 30,15,201 30,17,20 30,20,100"
    ),
    "bbands_mean_revert": (
        "10,10,1,60 10,30,4,90 20,10,2,70 20,20,3,80 20,30,1,60 30,10,4,80 "
        "30,20,1,90 30,30,2,70 40,15,3,75 40,25,2,85"
    ),
}


def _setting(text: str) -> Setting:
    """One written setting, as numbers."""
    return tuple(Decimal(t[:-1]) if t.endswith("d") else int(t) for t in text.split(","))


POOLED_FAMILY_SETS: dict[str, tuple[Setting, ...]] = {
    name: tuple(_setting(t) for t in text.split()) for name, text in _WRITTEN.items()
}
POOLED_MARKS = {
    "donchian_channel_breakout": "b41e2e1024386b7a",
    "connors_three_day_high_low": "3d92a80f6a8a5f90",
    "connors_double_7": "eab85af7d7e50554",
    "williams_r": "9776cd4805666924",
    "donchian_fade_chop": "bc9c9899c1c55798",
    "weekly_reversal_jegadeesh": "df36a3963b8a1394",
    "clenow_momentum": "06909f5253b073b5",
    "weinstein_stage": "50945a0641a17fb6",
    "keltner_channel_trend": "d322b331a51c846e",
    "connors_rsi2": "1b64f09b6e66bbad",
    "connors_percent_b": "f79a0f3f321cd470",
    "faber_tactical": "58708f7b263b8abc",
    "kell_breakout": "c4442acfd247491d",
    "bollinger_squeeze": "f41560762ddc2467",
    "dual_momentum": "5e961d1232078d19",
    "dan_zanger_breakout": "1837d0ed65d630f0",
    "minervini_breakout": "f2952e01a6472fe8",
    "raschke_swing": "20f4f9c5ab0d9742",
    "demark_sequential": "9a087734cc758b72",
    "darvas_box": "bca37b91b7eaaeba",
    "mansfield_rs_momentum": "824d3a86eb4874c8",
    "zweig_breadth_thrust": "2025eec70798579c",
    "ema_cross": "a13073ae055b33aa",
    "triple_ema_stack": "e1e543a72cb99aae",
    "price_vs_ema_vs_time": "09db4f40ba223da4",
    "ema_pullback_reclaim": "1cdcc135db0ef262",
    "rsi_trend_50": "771228021ae7e3f7",
    "rsi_momentum_ema": "ec22b1dda869127f",
    "donchian_breakout": "d8c2f17cd5faea40",
    "keltner_breakout": "ad61163f8f11c1da",
    "bb_squeeze_breakout": "4605a535e2618267",
    "super_trend": "b8824c51d3a49eb7",
    "macd_zero_cross": "add1e84d89cfaaea",
    "macd_signal_cross": "ecda7467ca829467",
    "cci_mean_revert": "4b1b0ebc71e11779",
    "cci_trend": "1431d4a947edbf72",
    "ema_distance_revert": "15bcb3ac3dc442f6",
    "rsi_mean_revert": "b2e221cbec99b74e",
    "avwap_mean_revert_week": "1920b0f619cec0ee",
    "avwap_mean_revert_low": "f652fd6a7d5f8555",
    "avwap_mean_revert_high": "f652fd6a7d5f8555",
    "obv": "4ba107785f8ef815",
    "rel_volume_breakout": "01e128284451ede6",
    "roc": "272b15e798edcffb",
    "ichimoku": "6cc98712b628052c",
    "parabolic_sar": "9504f2b44673b015",
    "z_score_mean_revert": "b66f61b254f89774",
    "rsi_range_grid": "a7bb67dc6086c981",
    "stoch_rsi_revert": "77603249fdbb11e2",
    "stoch_rsi_two_lengths": "bcdd4fe9df911fef",
    "mfi_revert": "4e7dbb91f5b2157d",
    "bbands_mean_revert": "b97c3b57b9812b39",
    "bbands_ema_revert": "e0ed00e933a24126",
}


def mark(settings: tuple[Setting, ...]) -> str:
    """The seal of a written set."""
    return hashlib.sha256(repr(settings).encode()).hexdigest()[:16]


def chosen(family: str) -> tuple[Setting, ...]:
    """The family's written settings; KeyError for an unknown family, ValueError if changed."""
    if family not in POOLED_MARKS:
        raise KeyError(f"{family}: no pooled settings are written for this name")
    settings = POOLED_FAMILY_SETS[family]
    if mark(settings) != POOLED_MARKS[family]:
        raise ValueError(f"{family}: its pooled settings differ from their mark")
    return settings
