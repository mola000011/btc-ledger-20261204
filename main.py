#!/usr/bin/env python3
"""LedgerHold: a BTC-first trading bot for the BTC Ledger bounty.

Idea (see STRATEGY.md for the full reasoning):
  * Stay in BTC almost the whole window. Alts vs BTC move ~0.35% per
    15-minute candle while a round trip costs 0.6% in fees, so frequent
    trading loses money and every drawdown is multiplied straight into
    the score (score = final BTC x (1 - worst drawdown)).
  * One tiny "token" trade at the start (buy 20% ETH, sell one step
    later) so the entry always has at least one filled trade, which the
    rules require for prize eligibility.
  * One late, heavily confirmed entry: at step 240 (48 steps before the
    end) check whether the three alts' average trailing-48-step return
    is above +3%. If yes, buy 33% of holdings in each of ETH, SOL and
    RAY — but only in an asset whose OWN trailing-48-step return is
    positive. The average can clear +3% while one asset is falling
    against BTC, and buying that one would drag the entry and deepen
    the drawdown the score multiplies in. A 48-step window needs a real
    move to clear +3%, so noise does not trigger it; entering late caps
    the drawdown exposure to the last 47 steps of the window.
  * Otherwise hold BTC to the end.

The bot mirrors the engine's balances from the lines it sees (it is
never told its balance): BTC balance, quantities, latest closes, and
pending fills. All arithmetic is exact integer math in pBTC, matching
the kit harness. No randomness, no time, no network, stdlib only, so
two runs on the same candles give identical decisions.
"""

import json
import sys

PBTC = 10 ** 12            # 1 BTC in pBTC
START = PBTC               # starting balance
FEE_BPS = 30               # 0.3% fee per trade
BPS = 10_000
STEP_MS = 15 * 60 * 1000   # 15 minutes per candle
ASSETS = ("ETH", "SOL", "RAY")
ENTRY_PCT = 33             # percent of holdings per asset on the late entry
ENTRY_STEP = 240           # step at which the late entry is evaluated
ENTRY_LOOKBACK = 48        # trailing steps for the entry signal
ENTRY_THRESHOLD = 0.03     # average trailing return needed to enter
TOKEN_PCT = 20             # percent for the token trade


def after_fee(x):
    return (x * (BPS - FEE_BPS)) // BPS


def value(qty, price):
    return (qty * price) // PBTC


class Bot:
    def __init__(self):
        self.btc = START
        self.qty = {a: 0 for a in ASSETS}
        self.latest = {}                       # asset -> latest close (pBTC)
        self.closes = {a: [] for a in ASSETS}  # asset -> list of closes
        self.pending = {}  # asset -> (side, amount_or_qty, t_decided)
        self.step = -1
        self.step_t = None
        self.token_bought = False
        self.token_sold = False
        self.entry_armed = False   # signal fired at ENTRY_STEP
        self.entry_ok = set()      # assets whose own trailing return is positive
        self.entry_bought = set()  # assets already bought for the entry

    # -- ledger mirror -------------------------------------------------
    def on_line(self, cd):
        a, t = cd["asset"], cd["t"]
        if t != self.step_t:
            self.step += 1
            self.step_t = t
        # A pending order for this asset fills at this candle's open if
        # this is the very next step after the decision.
        p = self.pending.pop(a, None)
        if p is not None:
            side, amt, t0 = p
            if t == t0 + STEP_MS:
                if side == "buy":
                    q = (after_fee(amt) * PBTC) // cd["open"]
                    if q > 0:
                        self.btc -= amt
                        self.qty[a] += q
                else:  # sell
                    gross = value(amt, cd["open"])
                    self.btc += after_fee(gross)
                    self.qty[a] -= amt
            # else: no candle at the next step -> order rejected, nothing changes
        self.latest[a] = cd["close"]
        self.closes[a].append(cd["close"])

    def equity(self):
        e = self.btc
        for a, q in self.qty.items():
            if q > 0:
                e += value(q, self.latest[a])
        return e

    def free_btc(self):
        waiting = sum(amt for (side, amt, _) in self.pending.values()
                      if side == "buy")
        return self.btc - waiting

    def trailing_return(self, a, n):
        closes = self.closes[a]
        if len(closes) <= n:
            return None
        return closes[-1] / closes[-1 - n] - 1.0

    # -- decisions -----------------------------------------------------
    def decide(self, cd):
        a = cd["asset"]
        k = self.step

        # Token trade: buy 20% ETH at step 2, sell at the first ETH line
        # at or after step 3 where we hold it. One step of exposure.
        if not self.token_bought and k == 2 and a == "ETH":
            spend = (self.equity() * TOKEN_PCT) // 100
            if 0 < spend <= self.free_btc():
                self.pending[a] = ("buy", spend, cd["t"])
                self.token_bought = True
                return {"action": "buy", "pct": TOKEN_PCT}
        if (self.token_bought and not self.token_sold and k >= 3
                and a == "ETH" and self.qty[a] > 0):
            self.pending[a] = ("sell", self.qty[a], cd["t"])
            self.token_sold = True
            return {"action": "sell", "pct": 100}

        # Late entry: evaluate the signal once, on the first line of
        # ENTRY_STEP, from the trailing-48-step returns of all three alts.
        # The average arms the entry, but an asset is bought only when its
        # own trailing return is positive (see the header): a falling
        # asset is vetoed even when the average clears the bar.
        if k == ENTRY_STEP and not self.entry_armed and not self.entry_bought:
            rets = [self.trailing_return(s, ENTRY_LOOKBACK) for s in ASSETS]
            rets = [r for r in rets if r is not None]
            if rets and sum(rets) / len(rets) > ENTRY_THRESHOLD:
                self.entry_armed = True
                self.entry_ok = {s for s in ASSETS
                                 if (self.trailing_return(s, ENTRY_LOOKBACK)
                                     or 0) > 0}

        # Buy RAY at ENTRY_STEP, ETH and SOL at ENTRY_STEP + 1 (their
        # lines arrive one step later). If an asset has no candle at its
        # buy step, buy it at the next line we see for it.
        if self.entry_armed and a in self.entry_ok and a not in self.entry_bought:
            buy_step = ENTRY_STEP if a == "RAY" else ENTRY_STEP + 1
            if k >= buy_step:
                spend = (self.equity() * ENTRY_PCT) // 100
                if 0 < spend <= self.free_btc():
                    self.pending[a] = ("buy", spend, cd["t"])
                    self.entry_bought.add(a)
                    return {"action": "buy", "pct": ENTRY_PCT}

        return {"action": "hold"}


def main():
    bot = Bot()
    out = sys.stdout
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            cd = json.loads(line)
            candle = {
                "asset": cd["asset"],
                "t": int(cd["t"]),
                "open": int(cd["open"]),
                "high": int(cd["high"]),
                "low": int(cd["low"]),
                "close": int(cd["close"]),
            }
        except Exception:
            out.write('{"action":"hold"}\n')
            out.flush()
            continue
        try:
            bot.on_line(candle)
            answer = bot.decide(candle)
        except Exception:
            answer = {"action": "hold"}
        out.write(json.dumps(answer, separators=(",", ":")) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
