# Wave2 Five Leaders at Twenty Percent, Cap-Aware Momentum

[![make.fun](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-e74995a9.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-e74995a9) [![rank](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-e74995a9/shincanx/solbar-wave2-divaa-e3-j4m8x2/rank.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-e74995a9) [![reward](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-e74995a9/shincanx/solbar-wave2-divaa-e3-j4m8x2/reward.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-e74995a9)

Entry for the make.fun bounty [Solana 1H Bar Paper Sprint](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-e74995a9): a long-only paper-trading bot for the `bars-replay/v1` harness, ranked on final `net_pnl` over a future 72-bar window, where a prize requires beating the buy-and-hold baseline.

## Strategy

- Universe: FARTCOIN, JITOSOL, POPCAT, RAY, SOL, WETH, WIF (1h bars, $10,000 starting capital).
- The bot keeps its own close history per symbol and only acts when `seq >= 18` and `seq % 6 == 0`, i.e. a rebalance every six hours after an 18-bar warm-up of its own making.
- Score each symbol by its trailing 18-hour return, `close[seq] / close[seq-18] - 1`. The top five symbols with a strictly positive score are the leaders; cash is the default when fewer than five qualify, so a broad selloff is sat out rather than forced into the least-bad decliner.
- Held symbols that are not leaders are sold in full. Leaders are topped up toward a target of 20% of equity each — five leaders at 20% is fully invested, while each target stays five points below the 25% per-symbol cap, leaving headroom so drift or fill impact does not collide with the cap and waste a rebalance slot.
- A buy only happens when the current holding is below 90% of target, and its size is `min(target - value, cash available in this reply, 25% of equity - value)`. Sale proceeds from the same reply never fund buys. Orders under $1 are skipped as dust.
- `max_slippage_bps` is 10000 (a momentum order that fails to fill is worse than paying modelled impact), and the order list is trimmed to the per-bar cap sells-first so exits always survive.
- Fully deterministic: fixed universe order breaks score ties, no clock, no randomness, no environment reads.

## Parameters

| Parameter | Value |
|---|---|
| Lookback | 18 bars |
| Rebalance interval | every 6 bars, first at seq 18 |
| Leaders held | top 5 with score > 0 |
| Target per leader | 20% of equity |
| Per-symbol cap respected | 25% of equity |
| Top-up threshold | buy only below 90% of target |
| Minimum order | $1 |
| Max slippage | 10000 bps |

## Dev metrics

Local grade on the dev window (136 bars, kit `grade-local`, process driver with a python3.13 shim):

- net PnL: **+46.39 USDC** (return +0.464%)
- max drawdown: 2.92%
- trades: 27 over 6 symbols, 0 rejected
- fees: 64.72 USDC; at 2x fees net PnL would be -17.92 USDC
- guardrails met (>= 8 trades, max drawdown <= 25%)

## How to run

`main.py` is standard-library only and speaks `agent-fun/bars-replay/v1` over stdin/stdout via the vendored shim in `vendor/makefun_bars.py`. The grader runs it as `python3 -P -s main.py`; locally, grade it with the competition kit:

```
node cli/makefun.mjs grade-local --kit . --bot <this repository> --driver docker
```

## Final window

The scored final is a future 72-bar window. The design bets that 18-hour momentum, refreshed every six hours, with cash as the default in a falling tape and turnover kept low enough that fees do not eat the edge, beats simply holding the universe — while the 20%-per-name sizing keeps the book invested enough to stay in that race without ever fighting the 25% cap.
