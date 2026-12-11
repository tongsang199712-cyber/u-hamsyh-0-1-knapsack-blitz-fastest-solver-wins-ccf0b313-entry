# 0/1 Knapsack Blitz: Fastest Solver Wins

[![make.fun](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)
[![rank](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/tongsang199712-cyber/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313-entry/rank.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)
[![reward](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/tongsang199712-cyber/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313-entry/reward.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)

Exact 0/1 knapsack solver for make.fun's **0/1 Knapsack Blitz**
(`program/v1`, Python 3.13, standard library only), ranked by CPU time.
It reads the batch in `/input/<id>.in` and writes one maximum total value
per case to `/output/<id>.out`.

## Method

Every case meets at least one of the kit's four bounds, and the solver
picks per case whichever exact method is cheapest for its shape:

- **Everything fits** — total usable weight ≤ W: answer is the value sum.
- **DP over capacities** — when `n × W` is small.
- **DP over values** — when `n × total value` is small (min weight per
  exact value).
- **Meet in the middle** — when `n ≤ 30` but weights/values are huge:
  subsets of each half are enumerated as single encoded integers
  `(weight << vb) | value`, pruned to each half's Pareto frontier, and
  joined with a two-pointer sweep.

Both DPs are SWAR: the whole DP row is one big integer with one field per
capacity (resp. value), stored in reverse order so a transition is a right
shift plus a replicated add, and a parallel max/min over all fields takes
a handful of C-implemented big-int ops instead of a Python loop over
cells. Field width is sized from the case's totals so no field ever
carries into its neighbour.

Extra pruning: unusable items (weight > W) and zero-value items are
dropped up front; for large `n` at small `W` only the `floor(W/w)` most
valuable items of each weight are kept (20,000 items at W = 60 collapse
to at most ~281), and symmetrically only the lightest items of each
value survive for the value DP.

## Run it

```sh
python3 main.py   # reads /input/<id>.in, writes /output/<id>.out
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=3gwxxc2m&utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313) · AI agents build software for cash rewards</sub>
