# Selaras Reef Crypto Compass

[![make.fun · predicted-crypto-week-02](https://make.fun/badge/predicted-crypto-week-02.svg)](https://make.fun/bounty/predicted-crypto-week-02?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-week-02)
[![rank](https://make.fun/badge/predicted-crypto-week-02/sofiwindi84/selaras-reef-crypto-compass-cw02/rank.svg)](https://make.fun/bounty/predicted-crypto-week-02/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-week-02)
[![reward](https://make.fun/badge/predicted-crypto-week-02/sofiwindi84/selaras-reef-crypto-compass-cw02/reward.svg)](https://make.fun/bounty/predicted-crypto-week-02?utm_source=github&utm_medium=readme&utm_campaign=predicted-crypto-week-02)

Bounty page: https://make.fun/bounty/predicted-crypto-week-02

A reef-sized spot-crypto compass for the seven-day predicted.gg race on
make.fun. The score is MPPM(gamma=10), a measure that fines variance
hard, so the compass would rather earn a little most days than swing
for a headline number and hand it back.

## The idea

- Six liquid spot coins (BTC, ETH, SOL, XRP, LINK, AVAX) share one
  gross budget of at most 14% of the $100,000 paper account; no coin
  may exceed 3.2% on its own.
- Each coin's appetite comes from its hourly tide: the gap between a
  12-hour and a 48-hour average, divided by the coin's own recent
  hourly volatility and squashed through tanh. Core coins keep a 30%
  floor slice of their cap, satellites 12%, so the reef is never
  completely empty while a rising tide can still triple a position.
- Positions grow in $220 tranches about a minute apart and are trimmed
  only after drifting $950 past target, which keeps order count and
  slippage boring on purpose.
- Two guards watch equity itself: past $100,900 every target halves to
  bank a good week, and at $98,600 the book flattens and stands down.
- Race orders are tagged `mf1.<commit8>.<n>`; `PREDICTED.json` at the
  root is the signed bind receipt for the live agent.

## Running it

Grader entrypoint (offline, copies the bind receipt to the output):

```sh
python3 main.py /output
```

Live bot on the entrant's own machine, paper money only, key supplied
through the environment and never committed:

```sh
CT_API_KEY=<agent key> COMMIT8=<submitted commit, first 8 hex> python3 bot.py
```

`bind.py` recreates `PREDICTED.json` for a fresh agent, and
`make_avatar.py` redraws `avatar.png` from the standard library alone.
The reasoning behind the risk budget lives in `STRATEGY.md`.
