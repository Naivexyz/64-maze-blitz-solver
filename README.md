# 64-Maze Blitz: Fastest Python Solver

[![Bounty](https://make.fun/badge/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142.svg)](https://make.fun/competitions/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142)
[![Rank](https://make.fun/badge/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142/Naivexyz/64-maze-blitz-solver/rank.svg)](https://make.fun/competitions/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142)
[![Reward](https://make.fun/badge/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142/Naivexyz/64-maze-blitz-solver/reward.svg)](https://make.fun/competitions/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142)

A fast pure-stdlib Python solver for the [64-Maze Blitz](https://make.fun/competitions/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142) bounty: given a batch of up to 64 grid mazes (up to 120x120 each), print the minimum number of 4-directional steps from `S` to `E` per maze, or `-1` if unreachable. All hidden tests must finish within 0.75 seconds; fastest total CPU time wins.

## Usage

```bash
python3 main.py < input.txt > output.txt
# or with explicit files:
python3 main.py input.txt output.txt
```

Input format: first line `T` (1..64), then per maze a line `R C` followed by `R` lines of `C` characters (`.` open, `#` wall, `S` start, `E` exit). Output: one integer per maze.

## How it is fast

- **Bitset BFS (fast path):** the whole grid is a single Python big int, one bit per cell, with a wall padding column on each side of every row (stride `W = C + 2`). One BFS layer is a handful of C-level bigint shifts/ands — no per-cell Python loop, no masks needed (the padding columns are never in the open set, so horizontal shifts cannot leak into the next row). Rows are parsed with `bytes.translate` + `int(..., 2)`, both C-level; the whole input is read with one `sys.stdin.buffer.read()`.
- **Wall-free shortcut:** a maze with no walls is answered in O(1) with the Manhattan distance.
- **Thin-corridor fallback:** bitset BFS costs O(grid) per layer, which is wasteful when the frontier is tiny and the path is thousands of steps long (e.g. a snake corridor). If the frontier stays under 24 cells at both layer 48 and layer 96 (or a hard cap of `max(200, 2*(R+C))` layers is hit), the solver switches to a bidirectional deque BFS on a flat padded bytearray. The fallback expands one layer per side per round and returns the smallest meeting distance in the first meeting round, which is provably the shortest path for alternating level BFS.

## Local verification

Official sample passes (`8`, `-1`). A stress harness compared the solver against a plain deque-BFS reference on 304 random/edge mazes (sizes 2..30, wall densities 0–0.95, plus S-adjacent-to-E, 2x2, 2x120 and 120x2 cases) — all correct. Worst-case batches of 64 mazes at 120x120 (subprocess wall time on this machine, which was under parallel load at the time):

| Batch | Time |
|---|---|
| 64 open mazes, S/E at opposite corners | ~101 ms |
| 64 dense random mazes (35% walls) | ~207 ms |
| 64 mazes split by a full wall (unreachable) | ~185 ms |
| 64 snake corridors (7,140-step paths) | ~670 ms |

All well under the 0.75 s limit. Pure-Python standard library only; no third-party dependencies.
