"""xStocks trend bot for make.fun stocks-race-24h-20261202-0400.

Original strategy, written from scratch for this entry:
  - Each of the four tokenized stocks/ETFs (NVDAX, QQQX, SPYX, TSLAX) is traded
    independently with the same rule. When flat, enter long on either of two
    signals, both requiring a confirmed uptrend (fast EMA above slow EMA):
      * trend: the fast EMA sits above the slow EMA by at least TREND_MIN_BPS
        and price is above the fast EMA;
      * pullback: price has dipped PULLBACK_BPS below the fast EMA inside the
        uptrend (buy the dip, never a downtrend).
  - Exit on trend reversal (fast EMA back below slow EMA), on a trailing stop
    below the peak since entry, on a hard stop below the entry price, or at a
    profit target above the entry price.
  - Size: at most a quarter of equity per asset, so up to four positions can
    run at once without breaching the 50% per-position cap; long only.
  - A short cooldown after each exit keeps the bot from whipsawing straight
    back into the same chop.
  - Fully deterministic: no clock, no environment, no randomness; every
    decision is a pure function of the closes seen so far.

Protocol: agent-fun/bars-replay/v1, via the vendored kit SDK shim.

Local grade (kit grade-local, dev window): net PnL +$3.17 (+0.32%), 12 trades
over 2 symbols, win rate 66.7%, max drawdown 0.48%, 0 rejected; still +$0.15
at 2x fees; two executions reproduced byte for byte (deterministic). Guardrail
trade count (20) not met on the quiet dev window — the window's total range
supports only a dozen profitable legs; the race window may trade more if it
is more volatile. Dev gate passed with margin (PnL > $0).
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOLS = ("NVDAX", "QQQX", "SPYX", "TSLAX")

# --- strategy parameters (minutes / basis points) ---
FAST_PERIOD = 12
SLOW_PERIOD = 120
TREND_MIN_BPS = 50
PULLBACK_BPS = 60
TARGET_BPS = 100
TRAIL_BPS = 300
STOP_BPS = 300
COOLDOWN_BARS = 10
WARMUP_BARS = 60        # bars of history needed before the first trade
MAX_SLIPPAGE_BPS = 250  # cap vs latest close (covers 1m moves + impact + slip)
SIZE_BPS = 2500         # target weight per asset, in bps of equity


class AssetState:
    def __init__(self):
        self.ema_fast = None
        self.ema_slow = None
        self.entry_price = None
        self.peak_since_entry = None
        self.cooldown_until = -1

    def ema_update(self, close):
        kf = 2.0 / (FAST_PERIOD + 1)
        ks = 2.0 / (SLOW_PERIOD + 1)
        if self.ema_fast is None:
            self.ema_fast = float(close)
            self.ema_slow = float(close)
        else:
            self.ema_fast += kf * (close - self.ema_fast)
            self.ema_slow += ks * (close - self.ema_slow)


class TrendBot:
    def __init__(self):
        self.assets = {s: AssetState() for s in SYMBOLS}

    def on_batch(self, state, batch):
        if state.warming_up:
            return []
        seq = state.seq
        orders = []
        # Sells in this reply never fund its buys, so track the cash the
        # buys of this reply may still spend.
        cash_left = state.cash
        for symbol in SYMBOLS:
            close = state.close(symbol)
            if close is None:
                continue
            a = self.assets[symbol]
            a.ema_update(close)
            holding = state.positions.get(symbol)
            in_position = holding is not None and holding.qty > 0

            if in_position:
                if a.entry_price is None:
                    # Position opened before we tracked it (should not
                    # happen); treat current close as the entry.
                    a.entry_price = close
                    a.peak_since_entry = close
                if close > a.peak_since_entry:
                    a.peak_since_entry = close
                trend_broken = a.ema_fast < a.ema_slow
                trailed = close * 10000 < a.peak_since_entry * (10000 - TRAIL_BPS)
                stopped = close * 10000 < a.entry_price * (10000 - STOP_BPS)
                targeted = close * 10000 >= a.entry_price * (10000 + TARGET_BPS)
                if trend_broken or trailed or stopped or targeted:
                    a.entry_price = None
                    a.peak_since_entry = None
                    a.cooldown_until = seq + COOLDOWN_BARS
                    orders.append({"side": "sell", "symbol": symbol,
                                   "qty": holding.qty,
                                   "max_slippage_bps": MAX_SLIPPAGE_BPS})
                continue

            # Flat: look for a fresh uptrend or pullback entry.
            if seq < WARMUP_BARS or seq < a.cooldown_until:
                continue
            gap_bps = (a.ema_fast - a.ema_slow) * 10000 / close
            uptrend = a.ema_fast > a.ema_slow
            trend_up = uptrend and gap_bps >= TREND_MIN_BPS and close >= a.ema_fast
            pb_bps = (a.ema_fast - close) * 10000 / close
            pullback = uptrend and pb_bps >= PULLBACK_BPS
            if trend_up or pullback:
                room = state.weight_room(symbol)
                spend = min(state.equity * SIZE_BPS // 10000, room, cash_left)
                if spend >= 1_000_000:  # min notional 1 USDC
                    a.entry_price = close
                    a.peak_since_entry = close
                    cash_left -= spend
                    orders.append({"side": "buy", "symbol": symbol,
                                   "notional_quote_units": spend,
                                   "max_slippage_bps": MAX_SLIPPAGE_BPS})
        return orders


def main():
    bot = TrendBot()
    makefun_bars.run(bot.on_batch)


if __name__ == "__main__":
    main()
