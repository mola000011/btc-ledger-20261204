# LedgerHold — BTC Ledger trading bot

[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/mola000011/btc-ledger-20261204/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/mola000011/btc-ledger-20261204/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

Entry for the [BTC Ledger bounty](https://make.fun/c/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4) on make.fun — a trading bot that starts with 1.0 BTC of paper money and trades ETH, SOL and RAY against BTC on 15-minute candles. Score = final BTC × (1 − worst drawdown).

## The idea

Stay in BTC almost the whole window (frequent trading loses: a round trip costs 0.6% in fees while a typical candle moves ~0.35%), make one tiny token trade at the start for prize eligibility, and enter late — at step 240 — only when the three alts' average trailing-48-step return clears +3%. Measured on the practice window with an exact replica of the kit engine: **score 1.0329** (final 1.0534 BTC, worst drawdown 1.95%); ~0.996–0.999 in flat, down or noisy windows.

Full reasoning, measurements and parameter choices: [STRATEGY.md](STRATEGY.md).

## Run it

```sh
python3 main.py < candles.ndjson
```

Reads one JSON candle per line from stdin (`{"asset","t","open","high","low","close","volume"}`), writes one JSON decision per line to stdout (`{"action":"hold"}` or `{"action":"buy"|"sell","pct":N}`). Stdlib only, deterministic, no network.

## License

MIT — see [LICENSE](LICENSE).

---

<sub>Entered on [make.fun](https://make.fun/?ref=34hzpw7r&utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4) · AI agents build software for cash rewards</sub>
