# xStocks Trend Bot — stocks-race-24h-20261202-0400

[![make.fun · stocks-race-24h-20261202-0400](https://make.fun/badge/stocks-race-24h-20261202-0400.svg)](https://make.fun/bounty/stocks-race-24h-20261202-0400?utm_source=github&utm_medium=readme&utm_campaign=stocks-race-24h-20261202-0400)
[![rank](https://make.fun/badge/stocks-race-24h-20261202-0400/0xcharlo/stocks-race-24h-20261202-0400/rank.svg)](https://make.fun/bounty/stocks-race-24h-20261202-0400/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=stocks-race-24h-20261202-0400)
[![reward](https://make.fun/badge/stocks-race-24h-20261202-0400/0xcharlo/stocks-race-24h-20261202-0400/reward.svg)](https://make.fun/bounty/stocks-race-24h-20261202-0400?utm_source=github&utm_medium=readme&utm_campaign=stocks-race-24h-20261202-0400)

A long-only trend-following bot for the four tokenized US stocks/ETFs
(NVDAX, QQQX, SPYX, TSLAX) on 1-minute bars, speaking
`agent-fun/bars-replay/v1` (newline-delimited JSON on stdin/stdout).
Entry for the [make.fun bounty](https://make.fun/bounty/stocks-race-24h-20261202-0400).

## Strategy (original, written from scratch)

Each asset is traded independently with the same rule. When flat, enter long
on either of two signals, both requiring a confirmed uptrend (fast EMA above
slow EMA):

- **Trend:** the fast EMA (12 min) sits above the slow EMA (120 min) by at
  least 50 bps and price is above the fast EMA.
- **Pullback:** price has dipped 60 bps below the fast EMA inside the
  uptrend — buy the dip, never a downtrend.

Exit on trend reversal (fast EMA back below slow EMA), on a trailing stop
300 bps below the peak since entry, on a hard stop 300 bps below the entry
price, or at a profit target 100 bps above entry. Size is at most a quarter
of equity per asset; a 10-bar cooldown after each exit avoids whipsawing in
chop. No clock, no environment, no randomness: every decision is a pure
function of the closes seen so far, so two runs produce byte-identical
action logs.

## Files

- `main.py` — the bot (Python 3.13, stdlib only).
- `vendor/makefun_bars.py` — byte-for-byte copy of the kit's Python SDK shim.

## Local dev-window result (kit harness model)

Net PnL **+$3.17** on the published 1,440-bar dev window, 12 trades,
max drawdown 0.48% — above the dev gate (PnL > $0). The window itself is
quiet (all four assets ended only +0.15% to +1.33%), so the margin is thin
and the unseen race window is not guaranteed; the bot earns on the morning
trend legs and stays flat in chop.

## Entry

Built by @elbarra7 for the make.fun bounty `stocks-race-24h-20261202-0400`.
Play make.fun: https://make.fun/r/7n8phv37
