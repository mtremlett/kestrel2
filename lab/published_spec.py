"""published_spec - THE SPEC BOOK'S PUBLICATIONS: each ranged daily row of `lab/catalogue.toml` that
neither the ladder's first set nor the eponymous rules cover (his own list of 29 Nov), with its
source in words (his list, the author where one is known) and its known answers: series on which
the rule, worked by hand from its own words, buys and sells on stated bars and on no other.
Held to them by `lab.published.proven`, exactly as the other books' rules are: the desk's engine
and the cell must both give those trades, so a row of the grid that wins can go to the ladder.

A series is its closes (`lab/published_case.py`); bars are counted from 0, and a trade's bars are
the bars the rule decides on. Each row's working is its case's `why`, at the row's own settings.
"""

from __future__ import annotations

from collections.abc import Mapping

from lab.published_case import Published, known

_SPN = "the operator's backtest spec of 29 Nov"
_SPEC_DAILY_RISE = list(range(100, 300))  #: two hundred bars, a point a day up
_ZIGZAG = [100, 101] * 15  #: thirty bars on which a 20-bar CCI reads 66.7 at most

SPEC_PUBLISHED: Mapping[str, Published] = {
    "ema_cross": Published(
        f"{_SPN}, EMA_CROSS: the 45-day average of the close crossing over the 145-day, and back",
        (
            known(
                "flat at 100, bar 200 closes 200: the 45-day is 100 + 100 x 2/46 = 104.35 over the "
                "145-day's 101.37, and buys. Held at 200 for a hundred days, then 50 from bar 300: "
                "the 45-day falls as 50 + 148.8 x 0.9565^j, the 145-day as 50 + 124.8 x 0.9863^j, "
                "first under at j = 6, bar 305",
                [100] * 200 + [200] * 100 + [50] * 40,
                ((200, 305),),
            ),
        ),
    ),
    "triple_ema_stack": Published(
        f"{_SPN}, TRIPLE_EMA_STACK: in while the 25-, 85- and 145-day averages stand fast over "
        "middle over slow, out when that order breaks",
        (
            known(
                "a point a day up: all three exist at bar 144 and, the nearer average the "
                "higher, are stacked, and buys. From 299 at bar 199 it falls 3 a day: the 25-day "
                "first meets the 85-day on bar 223 and the order breaks",
                [*_SPEC_DAILY_RISE, *(300 - 3 * k for k in range(1, 80))],
                ((144, 223),),
            ),
        ),
    ),
    "price_vs_ema_vs_time": Published(
        f"{_SPN}, PRICE_VS_EMA_VS_TIME: in while the close stands over its 105-day average, out "
        "on a close under it",
        (
            known(
                "flat at 100, bar 120 closes 110, over its average of 100.19, and buys; held at "
                "110, bar 131 closes 90, under the average, and sells",
                [100] * 120 + [110] * 11 + [90] * 20,
                ((120, 131),),
            ),
        ),
    ),
    "ema_pullback_reclaim": Published(
        f"{_SPN}, EMA_PULLBACK_RECLAIM: in an uptrend, buy the close back over its 45-day "
        "average while the RSI(14) is at or under 62; sell a close under the 165-day average",
        (
            known(
                "a point a day to 299: the RSI is 100, so no buy. Two closes of 250 (RSI 21.0) "
                "and bar 202 closes 300, back over its 45-day, with the RSI at 59.2 after the "
                "dip: buys. Bar 205 closes 100, under the 165-day, and sells",
                [*_SPEC_DAILY_RISE, 250, 250, 300, 300, 300, *[100] * 5],
                ((202, 205),),
            ),
        ),
    ),
    "rsi_trend_50": Published(
        f"{_SPN}, RSI_TREND_50: buy as Wilder's RSI(14) crosses over 50 with the close over its "
        "25-day average, sell as it falls back to 50",
        (
            known(
                "thirty days down a point: the RSI is 0. Bar 30 closes 80, RSI 40.9; bar 31 "
                "closes 90, RSI 60.3 over 50 and the close 6.7 over its average: buys. Bar 34 "
                "tops at 120 and from bar 35 it falls: the RSI is 57.1 at bar 36 "
                "and 48.9 at bar 37, "
                "and sells",
                [100 - k for k in range(30)]
                + [70 + 10 * k for k in range(1, 6)]
                + [120 - 10 * k for k in range(1, 8)],
                ((31, 37),),
            ),
        ),
    ),
    "rsi_momentum_ema": Published(
        f"{_SPN}, RSI_MOMENTUM_EMA: over the 165-day average, buy as the RSI(14) crosses over 51, "
        "sell when it is over 73 or on a close under the 45-day average",
        (
            known(
                "a point a day to 299 (RSI 100), four falls of 4: the RSI is 42.0 at bar 203; "
                "bar 204 closes 288 and the RSI is 52.4, crossing over 51: buys. It climbs "
                "60.0, 66.0, 70.6 and bar 208 is 74.4, over 73: sells",
                [
                    *_SPEC_DAILY_RISE,
                    *(299 - 4 * k for k in range(1, 5)),
                    *(283 + 5 * k for k in range(1, 12)),
                ],
                ((204, 208),),
            ),
        ),
    ),
    "donchian_breakout": Published(
        f"{_SPN}, DONCHIAN_BREAKOUT: over its 105-day average, buy a close over the highest high "
        "of the 45 bars before; sell a close under the lowest low of the 44 before, or the average",
        (
            known(
                "flat at 100 (highs 100.5), bar 120 closes 105, over them and its average: buys. "
                "Fifty bars at 120 (lows 119.5, the average 112.3); bar 171 closes 119, under "
                "the lows and over the average: sells on the channel alone",
                [100] * 120 + [105] + [120] * 50 + [119] * 5,
                ((120, 171),),
            ),
        ),
    ),
    "keltner_breakout": Published(
        f"{_SPN}, KELTNER_BREAKOUT: buy a close over the 103-day average plus 2 of the 15-day "
        "average true range; sell a close under the average",
        (
            known(
                "flat at 100 with a true range of 1: bar 120 closes 103, the true range 3.5, "
                "its average 1.17, the band 100.06 + 2.33 = 102.39: buys. Bar 125 closes 90, "
                "under the average, and sells",
                [100] * 120 + [103] * 5 + [90] * 10,
                ((120, 125),),
            ),
        ),
    ),
    "bb_squeeze_breakout": Published(
        "Bollinger on Bollinger Bands (2001), the squeeze, as "
        f"{_SPN}, BB_SQUEEZE_BREAKOUT: buy a close over the upper band the bar after the width "
        "was the narrowest of the last 25; sell a close under the band's average",
        (
            known(
                "forty days alternating 100 and 104, then thirty at 100: bar 69 has no width, the "
                "narrowest; bar 70 closes 101 over its upper band of 100.43: buys. Bar 73 "
                "closes 95, under the average of 99.9, and sells",
                [100, 104] * 20 + [100] * 30 + [101] * 3 + [95] * 3,
                ((70, 73),),
            ),
        ),
    ),
    "super_trend": Published(
        f"Seban's Supertrend (14 days, 2.5 average true ranges), as {_SPN}, SUPER_TREND: buy a "
        "close over the day before's upper band, sell a close under its lower",
        (
            known(
                "fourteen days with a true range of 2: the upper band 100 + 2.5 x 2 = 105. Bar 14 "
                "closes 110: buys; its lower band is 110 - 2.5 x 2.64 = 103.4, carried at 103.5 "
                "after a flat 110. Bar 16 closes 100, under it, and sells",
                [100] * 14 + [110, 110, 100],
                ((14, 16),),
                reach="1",
            ),
        ),
    ),
    "macd_zero_cross": Published(
        f"Appel's MACD, as {_SPN}, MACD_ZERO_CROSS: over the 103-day average, buy as the 9-day "
        "less the 40-day average crosses over zero, sell as it crosses under",
        (
            known(
                "flat at 100, bar 150 closes 120: the 9-day (104) is over the 40-day (100.9) and "
                "the close over its average: buys. Held at 120 sixty days, the 9-day is 120, the "
                "40-day 119; bar 210 closes 100: the 9-day 116, the 40-day 118.1: sells",
                [100] * 150 + [120] * 60 + [100] * 30,
                ((150, 210),),
            ),
        ),
    ),
    "cci_mean_revert": Published(
        f"Lambert's CCI(20), as {_SPN}, CCI_MEAN_REVERT: buy while it is under -125, sell while it "
        "is over 75",
        (
            known(
                "thirty days of 100 and 101 (CCI never past 66.7); bar 30 closes 90, the CCI "
                "is -666.7, under -125: buys. Bar 31 closes 100, 3.4, holds; bar 32 closes 110, "
                "439: sells",
                [*_ZIGZAG, 90, 100, 110, 110],
                ((30, 32),),
            ),
        ),
    ),
    "cci_trend": Published(
        f"Lambert's CCI(20), as {_SPN}, CCI_TREND: over the 103-day average, buy as it crosses "
        "over 75, sell on a close under that average",
        (
            known(
                "a hundred and twenty days of 100 and 101: the CCI is 66.7 at most. Bar 120 "
                "closes 110: crossing over 75 with the close over its average, it buys. Bar 125 "
                "closes 90, under the average, and sells",
                [100, 101] * 60 + [110] * 5 + [90] * 5,
                ((120, 125),),
            ),
        ),
    ),
    "ema_distance_revert": Published(
        f"{_SPN}, EMA_DISTANCE_REVERT: buy a close more than 1 per cent under its 103-day "
        "average, sell a close back over it",
        (
            known(
                "flat at 100, bar 120 closes 98, 1.9 per cent under its average of 99.96: buys. "
                "Held at 98, bar 125 closes 101, over the average: sells",
                [100] * 120 + [98] * 5 + [101] * 3,
                ((120, 125),),
            ),
        ),
    ),
    "rsi_mean_revert": Published(
        f"Wilder's RSI(14), as {_SPN}, RSI_MEAN_REVERT: over the 103-day average, buy at or under "
        "27, sell over 72 or on a close under the average",
        (
            known(
                "a point a day to 249, then falls of 4: the RSI is 30.9 at bar 155 and 26.9 at "
                "bar 156, the close still over its average: buys. Rises of 10: 47.7, 57.9, 65.2, "
                "70.7, and bar 162 is 74.9, over 72: sells",
                [
                    *range(100, 250),
                    *(249 - 4 * k for k in range(1, 9)),
                    *(221 + 10 * k for k in range(1, 6)),
                ],
                ((156, 162),),
            ),
        ),
    ),
    "avwap_mean_revert_week": Published(
        "Shannon's anchored VWAP, as "
        f"{_SPN}, AVWAP_MEAN_REVERT_WEEK: buy a close more than 1 per cent under the volume-"
        "weighted price since the week's Monday, sell a close back at or over it",
        (
            known(
                "bars are days from Wednesday 1 January, so bar 5 is Monday 6 January. Four days "
                "of 100 and bar 8 closes 90: the week's average is 97.5, 7.7 per cent over it: "
                "buys. Bar 9 closes 100 over the average of 98: sells",
                [100] * 8 + [90, 100],
                ((8, 9),),
            ),
            known(
                "a Monday's fall is its own week's average: bar 5 closes 90 on 90, not under it",
                [100] * 5 + [90, 90],
                (),
            ),
        ),
    ),
    "avwap_mean_revert_low": Published(
        "Shannon's anchored VWAP, as "
        f"{_SPN}, AVWAP_MEAN_REVERT_LOW: buy a close more than 1 per cent under the volume-"
        "weighted price since the latest lowest low of 20 bars, sell a close back at or over it",
        (
            known(
                "twenty days of 100; bar 20 closes 90, the lowest low and its own anchor, so not "
                "under it; bar 21 closes 100, over the average of 95. Bar 22 closes 91 against "
                "93.67: 2.9 per cent under, buys. Bar 23 closes 100 over 95.25: sells",
                [100] * 20 + [90, 100, 91, 100],
                ((22, 23),),
            ),
        ),
    ),
    "avwap_mean_revert_high": Published(
        "Shannon's anchored VWAP, as "
        f"{_SPN}, AVWAP_MEAN_REVERT_HIGH: buy a close more than 1 per cent under the volume-"
        "weighted price since the latest highest high of 20 bars, sell a close back at or over it",
        (
            known(
                "twenty days of 100; bar 20 closes 110, the highest high and its own anchor. Bar "
                "21 closes 100 against 105: 4.8 per cent under, buys. Bar 22 closes 100 under "
                "103.3, holds; bar 23 closes 107 over 104.25: sells",
                [100] * 20 + [110, 100, 100, 107],
                ((21, 23),),
            ),
        ),
    ),
}
