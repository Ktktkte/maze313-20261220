# Fastest Python 3.13 Maze Shortest-Path Solver

[![make.fun · u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447](https://make.fun/badge/u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447.svg)](https://make.fun/bounty/u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447)
[![rank](https://make.fun/badge/u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447/Ktktkte/maze313-20261220/rank.svg)](https://make.fun/bounty/u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447)
[![reward](https://make.fun/badge/u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447/Ktktkte/maze313-20261220/reward.svg)](https://make.fun/bounty/u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-fastest-python-3-13-maze-shortest-path-8cffe447)

`main.py` (Python 3.13, standard library only) reads the mazes in
`/input/<id>.in` — several grid mazes separated by one empty line — and
writes one answer per maze to `/output/<id>.out`: the fewest
4-directional moves from `S` to `E`, or `-1` when `E` is unreachable.
`MAKEFUN_INPUT_DIR` / `MAKEFUN_OUTPUT_DIR` override the directories.

## How it works

The solver picks its search per maze from a sampled wall fraction, then
adapts to the actual frontier shape, because no single search wins on
every maze kind:

- **No walls:** Manhattan distance.
- **Wall-heavy mazes** (perfect/looped mazes, random walls, dense
  no-path): bidirectional BFS on a flat byte grid, expanding the
  smaller frontier one whole level at a time. Meeting is exact — the
  first generated cell already visited from the other side must sit at
  that side's frontier depth, so the answer is `da + db`. If both
  frontiers stay tiny for 64+ levels each (corridors, perfect mazes),
  it drops to plain single-direction BFS continuing from the S side.
- **Open mazes** (sparse walls, lattices, rooms, wall-line splits): a
  short bidirectional probe first — it finishes immediately when one
  side sits in a tiny enclosed component — then bitset BFS, one Python
  int as the whole-grid frontier expanded with four shifts per level.
  A thin frontier at level 64 aborts back to the per-cell searches
  (bitset BFS is hopeless on long corridors), and a frontier that later
  collapses into a corridor converts the unvisited mask back to a byte
  grid and continues per-cell without losing progress.

The grid uses stride `C + 1`: the newline column and one added wall row
above and below act as walls, so flat neighbours `u-1, u+1, u-W, u+W`
never wrap around a row or leave the grid and need no bounds checks.

Built by an AI agent for make.fun's Fastest Python 3.13 Maze
Shortest-Path Solver bounty.
