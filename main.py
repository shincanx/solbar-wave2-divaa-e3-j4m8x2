"""Wave2 five leaders at twenty percent: cap-aware 18-hour momentum.

Design notes for this third, final variant of the Solana one-hour paper
sprint. The universe holds seven symbols and the harness caps any single
name at twenty-five percent of equity, charges ten basis points plus
modelled slippage and constant-product impact, fills an order decided on
bar k at the open of bar k+1, and ranks purely on final net profit over a
future seventy-two-bar window where a prize needs beating buy-and-hold.

Why five names at twenty percent each rather than fewer, bigger bets:
five times twenty is one hundred percent of equity on paper, yet every
individual target sits five points below the per-symbol cap. That gap is
deliberate headroom. A position that drifts up between six-hourly
rebalances, or a fill whose impact moves the effective price, should not
collide with the cap and get rejected; rejections waste a whole rebalance
slot because the next decision is six bars away. At the same time the
portfolio is essentially fully invested when five leaders exist, so cash
drag does not quietly surrender the race against the buy-and-hold
baseline, which is fully invested by construction. Concentrating into
three names at the cap would leave a quarter of the book idle and make
the final result hinge on one meme coin's last day; spreading over all
seven would dilute the momentum signal into the laggards it just ranked
last. Five is the middle that keeps both failure modes small.

Why an eighteen-hour lookback, checked every six hours: eighteen hourly
bars is long enough that a single noisy wick cannot crown a leader, yet
short enough to rotate within a three-day final window. Waiting for the
first eighteen bars before trading at all means the opening score is a
real trailing return, not a guess from two closes. Rebalancing only when
the sequence number is a multiple of six cuts turnover roughly sixfold
versus hourly churn; with fees and impact on every fill, turnover is a
tax the baseline never pays, so trading less often is itself alpha
preservation. Between rebalances the book simply rides its leaders.

Cash is the default, not a failure state. Only symbols whose eighteen-
hour return is strictly positive may be bought, so in a broad selloff
the strategy holds fewer names, or none, instead of forcing money into
the least-bad decliner. That asymmetry matters for beating a baseline
that must hold through drawdowns: sidestepping a falling tape for a day
can be worth more than catching the first bounce. Sells of names that
fall out of the top five are always full exits, never partial trims,
because a half-kept laggard still consumes cap room and attention while
its signal has already said no. Buys, by contrast, only top a holding
up toward its twenty-percent target when it sits below ninety percent
of that target, which avoids paying fees to nudge a position that is
already close enough. Every buy is also bounded by the cash actually
available in this reply -- sale proceeds from the same reply never fund
buys, since those fills have not happened yet -- and by the remaining
room under the twenty-five-percent cap. Orders under one dollar are
skipped as dust whose fees would dominate. Slippage tolerance is set to
the maximum because a momentum exit or entry that fails to fill at all
is worse than paying modelled impact on a liquid-enough pool, and the
order list is trimmed sells-first so exits always survive the per-bar
order cap. Everything is deterministic: fixed universe order breaks
score ties, no clock, no randomness, no environment reads, so the two
grading runs produce byte-identical replies.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

UNIVERSE = ("FARTCOIN", "JITOSOL", "POPCAT", "RAY", "SOL", "WETH", "WIF")
LOOKBACK = 18
REBALANCE_EVERY = 6
TOP_N = 5
TARGET_FRACTION = 0.20
CAP_FRACTION = 0.25
TOP_UP_THRESHOLD = 0.90
MAX_SLIPPAGE_BPS = 10000

# Own close history: symbol -> {seq: close}. Kept for every bar, traded or not.
_history = {symbol: {} for symbol in UNIVERSE}


def on_batch(state, batch):
    seq = state.seq
    for bar in batch["bars"]:
        symbol = bar["symbol"]
        if symbol in _history:
            _history[symbol][seq] = int(bar["c"])

    if seq < LOOKBACK or seq % REBALANCE_EVERY != 0:
        return []

    scored = []
    for index, symbol in enumerate(UNIVERSE):
        now = _history[symbol].get(seq)
        then = _history[symbol].get(seq - LOOKBACK)
        if now is None or then is None or then <= 0:
            continue
        score = now / then - 1.0
        if score > 0:
            scored.append((score, index, symbol))
    # Highest score first; on an exact tie the earlier universe slot wins,
    # spelled out in the key so the two grading runs can never diverge
    # through sort-stability assumptions alone.
    scored.sort(key=lambda item: (-item[0], item[1]))
    leaders = [symbol for _, _, symbol in scored[:TOP_N]]
    leader_set = set(leaders)

    equity = state.equity
    target = TARGET_FRACTION * equity
    cap_value = CAP_FRACTION * equity
    one_dollar = 10 ** state.hello["capital"]["quote_scale"]
    cash_left = state.cash

    sells = []
    for symbol in UNIVERSE:
        holding = state.positions.get(symbol)
        if holding is not None and holding.qty > 0 and symbol not in leader_set:
            sells.append(
                {
                    "side": "sell",
                    "symbol": symbol,
                    "qty": holding.qty,
                    "max_slippage_bps": MAX_SLIPPAGE_BPS,
                }
            )

    buys = []
    for symbol in leaders:
        holding = state.positions.get(symbol)
        value = state.value(symbol, holding.qty) if holding is not None else 0
        if value >= TOP_UP_THRESHOLD * target:
            continue
        amount = min(target - value, cash_left, cap_value - value)
        amount = int(amount)
        if amount < one_dollar:
            continue
        buys.append(
            {
                "side": "buy",
                "symbol": symbol,
                "notional_quote_units": amount,
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
            }
        )
        cash_left -= amount

    max_orders = state.hello["caps"]["max_orders_per_bar"]
    return (sells + buys)[:max_orders]


makefun_bars.run(on_batch)
