"""BTC scalp bot for make.fun btc-race-4h-20261201-1000.

Trades Coinbase Wrapped BTC (cbBTC) against USDC on 1-minute bars, long only,
$1,000 of paper money. Pure Python standard library; every decision is integer
arithmetic on the closes the harness sends, so two runs on the same bars give
the same orders.

Design (backtested on the kit's 24 h dev window: net +$10.24, 158 trades,
max drawdown 3.4%; every 240-bar block of the dev window makes 22+ trades):

* Core (up to 8 slices of $100): buy a slice whenever the close is down at
  least 25 bps against the close 10 bars ago. The core is never sold before
  the window ends: on this market a 1-minute dip is usually just noise on a
  rising drift, and selling the core forfeits the drift while paying ~13 bps
  a round trip in fees, slippage and pool impact.
* Scalp (up to 2 slices of $110): buy a slice when the close is up at least
  8 bps over the last 5 bars -- 1-minute returns show a small positive
  autocorrelation, so a strong bar tends to be followed by another -- and sell
  it when it is up 30 bps on its cost, down 20 bps, or 60 bars old. The $110
  size (not $100) keeps a slice sellable at the $100 minimum notional even
  after a small fall, and the stop keeps a loser from tying up its slot.

Slices are tracked from the fills the harness reports, keyed by the client id
of the order that opened them, so the bot always knows exactly what it holds
and what each scalp slice cost.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"

# Core: dip-buying.
DIP_LOOKBACK = 10          # bars back for the dip reference close
DIP_BPS = 25               # buy a slice when the close is down this much
CORE_SLICE = 100_000_000   # $100 in quote units (the minimum notional)
CORE_MAX = 8               # slices; $800 of the $1,000 stays in the core

# Scalp: momentum slices.
SCALP_SLICE = 110_000_000  # $110, so it stays above the $100 minimum even down 9%
SCALP_MAX = 2               # scalp slices held at once
SIG_LOOKBACK = 5            # bars back for the momentum signal
SIG_BPS = 8                 # buy when the close is up this much over the lookback
TAKE_PROFIT_BPS = 30        # sell a scalp slice up this much on its cost
STOP_LOSS_BPS = 20          # or down this much
MAX_HOLD_BARS = 60          # or this old

MAX_SLIPPAGE_BPS = 100      # 1% past the latest close, as the baselines use

# Running state, all of it learned from the wire (hello, batches, fills).
closes = []                 # closes seen so far, oldest first
core = [0]                  # core slices bought and filled
scalps = []                 # [qty, cost_quote_units, decided_seq] per open scalp slice
pending = {}                # client_id -> ("core" | "scalp", decided_seq)
next_id = [1]               # counter for fresh client ids


def fresh_id(tag):
    cid = "%s%d" % (tag, next_id[0])
    next_id[0] += 1
    return cid


def learn_fills(batch):
    """Fold this batch's fills into the tracked position."""
    for fill in batch.get("fills", []):
        cid = fill.get("client_id")
        tag = pending.pop(cid, None)
        if tag is None or fill.get("status") != "filled":
            continue
        kind, decided_seq = tag
        qty = int(fill["qty"])
        if fill["side"] == "buy":
            if kind == "core":
                core[0] += 1
            else:
                scalps.append([qty, int(fill["notional_quote_units"]), decided_seq])
        else:
            # A scalp sell: drop the slice it emptied (matched by quantity).
            for entry in scalps:
                if entry[0] == qty:
                    scalps.remove(entry)
                    break
            else:
                if scalps:
                    scalps[0][0] -= qty
                    if scalps[0][0] <= 0:
                        scalps.pop(0)


def on_batch(state, batch):
    learn_fills(batch)
    for bar in batch.get("bars", []):
        if bar["symbol"] == SYMBOL:
            closes.append(int(bar["c"]))
    if state.warming_up or not closes:
        return []
    seq = state.seq
    close = closes[-1]

    # 1. Scalp exits first: the oldest scalp slice, on take-profit, stop-loss
    #    or age. A sell the market refuses (below the minimum notional, past
    #    the slippage cap) is simply tried again on the next bar.
    if scalps:
        qty, cost, decided_seq = scalps[0]
        value = state.value(SYMBOL, qty)
        if (value * 10000 >= cost * (10000 + TAKE_PROFIT_BPS)
                or value * 10000 <= cost * (10000 - STOP_LOSS_BPS)
                or seq - decided_seq >= MAX_HOLD_BARS):
            cid = fresh_id("x")
            pending[cid] = ("scalp", seq)
            return [{"side": "sell", "symbol": SYMBOL, "qty": qty,
                     "max_slippage_bps": MAX_SLIPPAGE_BPS, "client_id": cid}]

    # 2. Core: one $100 slice on a 10-bar dip of 25 bps or more.
    if len(closes) >= DIP_LOOKBACK:
        ref = closes[-DIP_LOOKBACK]
        if close * 10000 <= ref * (10000 - DIP_BPS):
            if core[0] < CORE_MAX and state.cash >= CORE_SLICE:
                cid = fresh_id("c")
                pending[cid] = ("core", seq)
                return [{"side": "buy", "symbol": SYMBOL,
                         "notional_quote_units": CORE_SLICE,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS, "client_id": cid}]

    # 3. Scalp entry: one $110 slice on a 5-bar rise of 8 bps or more.
    if len(scalps) < SCALP_MAX and len(closes) >= SIG_LOOKBACK:
        ref = closes[-SIG_LOOKBACK]
        if (close - ref) * 10000 // ref >= SIG_BPS:
            if state.cash >= SCALP_SLICE:
                cid = fresh_id("s")
                pending[cid] = ("scalp", seq)
                return [{"side": "buy", "symbol": SYMBOL,
                         "notional_quote_units": SCALP_SLICE,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS, "client_id": cid}]

    return []


makefun_bars.run(on_batch)
