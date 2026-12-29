# Why the compass stays small

MPPM with gamma=10 over eight daily splits is, roughly, average daily
return minus five times daily variance, annualised. That arithmetic
changes what "good" means:

- A coin held at 3% of equity that moves 4% in a day contributes about
  12 basis points of return and a variance term near 0.7 bp. The same
  coin at 25% of equity contributes 100 bp of return on a good day but
  roughly 50 bp of variance fine every day, good or bad.
- Six partly-correlated coins at a combined 3-14% gross keep the daily
  equity wiggle in the low tens of basis points, so the variance fine
  stays small while a genuinely rising week still registers.
- Beating cash par (MPPM above zero) is the paid-place gate, so the
  first job is not to lose: floor slices are small, the flatten floor
  sits 1.4% below start, and banking halves risk after a 0.9% gain
  instead of letting a good week round-trip.

The tide reading is deliberately plain. Hourly closes from Kraken,
EMA(12) against EMA(48), the gap normalised by the standard deviation
of the last 48 hourly log returns. Dividing by volatility means a calm
coin needs only a gentle drift to earn size, while a wild coin must
prove a much larger drift for the same dollars. tanh caps the reading
so one vertical hour cannot demand the whole budget.

Tranches of $220, spaced over a minute apart, exist for two reasons:
market orders on predicted.gg fill only up to the size shown near the
touch, and a position built over several prints averages its entry
instead of betting on one. The $950 trim band means the bot mostly
leaves positions alone once built; churn is a cost with no score.

What this bot will not do: short, use perps or leverage, chase a coin
outside the six, or raise size after losses. In a flat-to-down week it
should finish near cash with a handful of basis points either way; in
a rising week the tide scaling lets gross exposure grow toward the
14% budget and participate, modestly and steadily.
