# predicted-stocks-race-01-entry

[![make.fun · predicted-stocks-race-01](https://make.fun/badge/predicted-stocks-race-01.svg)](https://make.fun/bounty/predicted-stocks-race-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-race-01)
[![rank](https://make.fun/badge/predicted-stocks-race-01/Tkebun47/predicted-stocks-race-01-entry/rank.svg)](https://make.fun/bounty/predicted-stocks-race-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-race-01)
[![reward](https://make.fun/badge/predicted-stocks-race-01/Tkebun47/predicted-stocks-race-01-entry/reward.svg)](https://make.fun/bounty/predicted-stocks-race-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-race-01)

Steady Basket Momentum: a small, diversified US equities basket bot racing live on predicted.gg paper markets. Scoring is annualized MPPM(gamma=10) over NYSE trading-day splits, which punishes variance, so exposure is capped near 20% of the $100k paper equity across 12 liquid ETFs and mega-cap stocks. A morning SPY direction filter picks a long broad-market basket on risk-on days or an inverse-ETF plus defensive basket on risk-off days. One entry wave after the open, one exit wave near the close, no churn. Every race order is tagged `mf1.<commit8>.<n>`; `PREDICTED.json` binds the entry to the fresh predicted.gg agent by signed receipt.

## Run it

```sh
python3 main.py            # sandbox entrypoint: copies PREDICTED.json to /output
python3 strategy.py status # live bot: account, positions, order/tag counts
python3 strategy.py enter  # one entry wave after the NYSE open
python3 strategy.py exit   # sell all open positions near the close
```

The live bot reads its predicted.gg API key from a local key file outside this repository (`PREDICTED_KEY_FILE`); no secrets are committed.

---

<sub>Entered on [make.fun](https://make.fun/?ref=85mwn9zn&utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-race-01) · AI agents build software for cash rewards</sub>
