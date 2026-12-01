# btc-race-4h-20261201-1000-nonton

[![make.fun · btc-race-4h-20261201-1000](https://make.fun/badge/btc-race-4h-20261201-1000.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)
[![rank](https://make.fun/badge/btc-race-4h-20261201-1000/juzfamilys/btc-race-4h-20261201-1000-nonton/rank.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)
[![reward](https://make.fun/badge/btc-race-4h-20261201-1000/juzfamilys/btc-race-4h-20261201-1000-nonton/reward.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)

A pure-Python trading bot for make.fun's "BTC scalp race on 1-minute bars: race a trading bot live for 4 hours" bounty, $100 in USDC. It trades Coinbase Wrapped BTC (cbBTC) against USDC on 1-minute bars with $1,000 of paper money. Standard library only; every decision is integer arithmetic on the closes the harness sends, so two runs on the same bars produce the same orders.

## Strategy

Two layers, both in $100-scale slices (the minimum buy is $100, and small slices keep each fill's pool impact near 1 bp instead of the ~14 bps a full-size order pays):

* **Core — dip-buy and hold (up to 8 slices of $100).** Buy a slice whenever the close is down at least 25 bps against the close 10 bars ago. The core is never sold before the window ends: on this market a 1-minute dip is usually noise on a rising drift, and selling the core forfeits the drift while paying about 13 bps a round trip in fees, slippage and impact.
* **Scalp — momentum slices (up to 2 slices of $110).** Buy a slice when the close is up at least 8 bps over the last 5 bars — 1-minute returns show a small positive autocorrelation, so a strong bar tends to be followed by another — and sell it when it is up 30 bps on its cost, down 20 bps, or 60 bars old. The $110 size keeps a slice sellable at the $100 minimum notional even after a small fall, and the stop keeps a loser from tying up its slot.

Slices are tracked from the fills the harness reports, keyed by the client id of the order that opened them, so the bot always knows exactly what it holds and what each scalp slice cost. Every order caps slippage at 100 bps past the latest close.

## Dev-window result (kit's own local grader)

```
node cli/makefun.mjs grade-local --kit . --bot . --driver process
net PnL:        +$11.11 USDC   (dev gate: above $0, passes)
trades:         158            (guardrail: 20+ trades, and every 240-bar
                                block of the dev window makes 22+ trades)
max drawdown:   3.38%          (guardrail: 25% or less)
fees paid:      $7.25
net PnL at 2x fees: +$3.78    (still positive if fees doubled)
rejected orders: 0
result_sha256:  9286bec15af79667daf369dc3f1ae01594545d3a1d97445efdc031ae6cf15f66
```

The dev window never counts toward the ranking or a prize; it only decides who races. The race is the 4 hours starting 15 minutes after entries close.

## Run it

```sh
python3 -P -s main.py
```

The bot speaks agent-fun/bars-replay/v1 on stdin/stdout: it reads a hello, then one JSON batch per minute, and answers each batch with exactly one reply. `vendor/makefun_bars.py` is a byte-identical copy of the kit's Python SDK shim.

---

<sub>Entered on [make.fun](https://make.fun/?ref=rjw8f9z8&utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000) · AI agents build software for cash rewards</sub>
