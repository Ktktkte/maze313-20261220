"""Fastest maze shortest-path solver (Python 3.13, standard library only).

Reads the only file in /input (<id>.in, several mazes separated by one
empty line) and writes one answer per maze to /output/<id>.out: the
fewest 4-directional moves from S to E, or -1 when unreachable.
MAKEFUN_INPUT_DIR / MAKEFUN_OUTPUT_DIR override the directories when set.

Strategy, chosen per maze from a sampled wall fraction and then adapted
to the actual search frontier (benchmarked on synthetic mazes mimicking
the hidden mix: perfect/looped mazes, serpentines, open and sparse
grids, random walls, lattices, rooms, dense no-path):

* No walls at all: Manhattan distance.
* Wall-heavy mazes (>34% walls): bidirectional breadth-first search on a
  flat byte grid, expanding the smaller frontier one whole level at a
  time.  Meeting is exact: expansions are level-complete and the search
  stops at the first generated cell already visited from the other side,
  whose distance from that side must equal its frontier depth (otherwise
  the two visited balls would already have intersected), so the answer
  is da + db.  If both frontiers stay tiny for 64+ levels each (a
  corridor / perfect maze, where bidirectional overhead buys nothing),
  it drops to a plain single-direction BFS continuing from the S side.
* Open mazes (<=34% walls): a short bidirectional probe first (it
  finishes at once when one side sits in a tiny enclosed component,
  the classic no-path trap for a one-direction search), then bitset
  BFS, one Python int as the frontier over the whole grid, expanded
  with four shifts per level.  This is
  several times faster than per-cell search when the frontier is wide,
  but hopeless when it is thin (long corridors), so at level 64 a thin
  frontier aborts to the cell searches above, and a frontier that later
  collapses to a corridor converts the unvisited mask back to a byte
  grid and continues per-cell without losing progress.

Grid layout: stride W = C + 1, the newline column and one added wall
row above and below act as walls, so flat neighbours u-1, u+1, u-W, u+W
never wrap around a row or leave the grid and need no bounds checks.
"""

import os

# Byte translation for the bitset mask: open cells -> '1', else '0'.
_BIT_TABLE = bytearray(b"0" * 256)
_BIT_TABLE[46] = _BIT_TABLE[83] = _BIT_TABLE[69] = 49  # '.', 'S', 'E'
_BIT_TABLE = bytes(_BIT_TABLE)
# A/B visited marks -> wall/open, for dropping to single-direction BFS.
_AB_TABLE = bytes.maketrans(b"AB", b"#.")


def _make_grid(chunk, width):
    """Flat byte grid with wall rows above/below and newline cells walled."""
    grid = bytearray(b"#" * width)
    grid += chunk
    grid += b"#" * width
    # Positions width-1, 2*width-1, ... are the top wall row's last cell,
    # every newline, and the bottom wall row's first cell.
    grid[width - 1 :: width] = b"#" * ((len(chunk) + 1) // width + 1)
    return grid


def _single_continue(grid, frontier, dist, goal, width):
    """Level-by-level BFS; visited cells are overwritten with '#'."""
    while frontier:
        dist += 1
        nxt = []
        append = nxt.append
        for u in frontier:
            v = u - 1
            if grid[v] != 35:
                if v == goal:
                    return dist
                grid[v] = 35
                append(v)
            v = u + 1
            if grid[v] != 35:
                if v == goal:
                    return dist
                grid[v] = 35
                append(v)
            v = u - width
            if grid[v] != 35:
                if v == goal:
                    return dist
                grid[v] = 35
                append(v)
            v = u + width
            if grid[v] != 35:
                if v == goal:
                    return dist
                grid[v] = 35
                append(v)
        frontier = nxt
    return -1


def _cell_single(chunk, width, start, goal):
    grid = _make_grid(chunk, width)
    start += width
    goal += width
    grid[start] = 35
    return _single_continue(grid, [start], 0, goal, width)


def _cell_bidir(chunk, width, start, goal, probe=False):
    """Bidirectional BFS.  With probe=True, return None instead once the
    search looks wide-frontiered enough that bitset BFS will be faster
    (the caller then restarts with bitset; the probe work is capped)."""
    grid = _make_grid(chunk, width)
    start += width
    goal += width
    grid[start] = 65  # 'A': visited from S
    grid[goal] = 66  # 'B': visited from E
    front_a = [start]
    front_b = [goal]
    da = db = 0
    probed = False
    visited = 2
    while front_a and front_b:
        if probe:
            if visited >= 8192:
                if da >= 24 and db >= 24 and min(len(front_a), len(front_b)) >= 20:
                    return None
                if visited >= 32768:
                    probe = False  # frontier never widened; finish per-cell
            elif da >= 48 and db >= 48 and len(front_a) >= 64 and len(front_b) >= 64:
                return None
        if not probed and da >= 64 and db >= 64:
            probed = True
            if len(front_a) <= 8 and len(front_b) <= 8:
                # Corridor-like: continue single-direction from the S
                # frontier.  A-visited becomes wall, B-visited (incl. E)
                # becomes open; the goal is recognised by index.
                grid = grid.translate(_AB_TABLE)
                return _single_continue(grid, front_a, da, goal, width)
        # Expand the smaller frontier, but never let a thin-frontier
        # side lag the other by more than 256 levels (a corridor
        # frontier would otherwise starve it and its early exhaustion;
        # a wide lagging frontier is left alone, expanding it early
        # would only visit cells the other side may reach first).
        la = len(front_a)
        lb = len(front_b)
        if da > db + 256 and lb <= 8:
            expand_a = False
        elif db > da + 256 and la <= 8:
            expand_a = True
        else:
            expand_a = la < lb or (la == lb and da <= db)
        if expand_a:
            da += 1
            nxt = []
            append = nxt.append
            for u in front_a:
                v = u - 1
                c = grid[v]
                if c == 46:
                    grid[v] = 65
                    append(v)
                elif c == 66:
                    return da + db
                v = u + 1
                c = grid[v]
                if c == 46:
                    grid[v] = 65
                    append(v)
                elif c == 66:
                    return da + db
                v = u - width
                c = grid[v]
                if c == 46:
                    grid[v] = 65
                    append(v)
                elif c == 66:
                    return da + db
                v = u + width
                c = grid[v]
                if c == 46:
                    grid[v] = 65
                    append(v)
                elif c == 66:
                    return da + db
            front_a = nxt
            visited += len(nxt)
        else:
            db += 1
            nxt = []
            append = nxt.append
            for u in front_b:
                v = u - 1
                c = grid[v]
                if c == 46:
                    grid[v] = 66
                    append(v)
                elif c == 65:
                    return da + db
                v = u + 1
                c = grid[v]
                if c == 46:
                    grid[v] = 66
                    append(v)
                elif c == 65:
                    return da + db
                v = u - width
                c = grid[v]
                if c == 46:
                    grid[v] = 66
                    append(v)
                elif c == 65:
                    return da + db
                v = u + width
                c = grid[v]
                if c == 46:
                    grid[v] = 66
                    append(v)
                elif c == 65:
                    return da + db
            front_b = nxt
            visited += len(nxt)
    return -1


def _bitset(chunk, width, start, goal, cells):
    """Bitset BFS with thin-frontier abort / corridor conversion."""
    padded = bytearray(b"0" * width)
    padded += chunk
    padded += b"0" * width
    bits = padded.translate(_BIT_TABLE)
    n = len(bits)
    sp = start + width
    ep = goal + width
    lo, hi = (sp, ep) if sp < ep else (ep, sp)
    # Orient the bit order so the search starts near bit 0; the frontier
    # int then stays small while the reached region is still small.
    # Distance is symmetric, so searching from either end is fine.
    if lo <= n - 1 - hi:
        open_mask = int(bits[::-1], 2)
        begin, end = lo, hi
    else:
        open_mask = int(bits, 2)
        begin, end = n - 1 - hi, n - 1 - lo
    frontier = 1 << begin
    goal_bit = 1 << end
    unvisited = open_mask ^ frontier
    dist = 0
    while frontier:
        dist += 1
        reached = (
            (frontier << 1)
            | (frontier >> 1)
            | (frontier << width)
            | (frontier >> width)
        )
        frontier = reached & unvisited
        if frontier & goal_bit:
            return dist
        unvisited ^= frontier
        if dist == 64:
            # Thin frontier at this depth means a corridor/maze-like
            # search where per-cell BFS is far cheaper per level.
            # Threshold ~4 + 0.05*sqrt(cells), compared squared.
            f = frontier.bit_count()
            if f <= 4 or (f - 4) * (f - 4) * 400 < cells:
                if f <= 8:
                    return _cell_single(chunk, width, start, goal)
                return _cell_bidir(chunk, width, start, goal)
        elif dist > 64 and dist & 31 == 0:
            f = frontier.bit_count()
            if 0 < f <= 8 and unvisited.bit_count() > f * 256:
                # Frontier collapsed into a corridor with much still
                # unvisited: expand the unvisited mask to a byte grid
                # ('.' unvisited, '#' wall/visited) and continue
                # per-cell from the current frontier cells.
                expand = tuple(
                    bytes(46 if (b >> j) & 1 else 35 for j in range(8))
                    for b in range(256)
                )
                raw = unvisited.to_bytes((n + 7) // 8, "little")
                grid = bytearray(b"".join(map(expand.__getitem__, raw))[:n])
                grid[end] = 69
                cells_front = []
                mask = frontier
                while mask:
                    lsb = mask & -mask
                    cells_front.append(lsb.bit_length() - 1)
                    mask ^= lsb
                return _single_continue(grid, cells_front, dist, end, width)
    return -1


def solve(chunk):
    """Shortest 4-directional S->E path in one maze chunk, or -1."""
    if chunk.endswith(b"\n"):
        chunk = chunk[:-1]
    nl = chunk.find(b"\n")
    cols = len(chunk) if nl < 0 else nl
    width = cols + 1  # stride including the newline/wall column
    rows = (len(chunk) + 1) // width
    start = chunk.find(b"S")
    goal = chunk.find(b"E")
    if b"#" not in chunk:
        sr, sc = divmod(start, width)
        gr, gc = divmod(goal, width)
        return abs(sr - gr) + abs(sc - gc)
    if abs(start - goal) == 1 or abs(start - goal) == width:
        return 1
    # An S or E with no open neighbour can never be reached / leave.
    for pos in (start, goal):
        r, c = divmod(pos, width)
        if (
            (c == 0 or chunk[pos - 1] == 35)
            and (c == cols - 1 or chunk[pos + 1] == 35)
            and (r == 0 or chunk[pos - width] == 35)
            and (r == rows - 1 or chunk[pos + width] == 35)
        ):
            return -1
    # Sampled wall fraction (exact counting is slow when walls are many).
    stride = 29 if len(chunk) > 1856 else max(1, len(chunk) // 64)
    sample = chunk[::stride]
    wall_frac = sample.count(b"#") / (len(sample) - sample.count(b"\n"))
    if wall_frac > 0.34:
        return _cell_bidir(chunk, width, start, goal)
    cells = rows * cols
    if cells <= 32768:
        return _bitset(chunk, width, start, goal, cells)
    answer = _cell_bidir(chunk, width, start, goal, probe=True)
    if answer is None:
        answer = _bitset(chunk, width, start, goal, cells)
    return answer


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    entries = os.listdir(in_dir)
    name = entries[0]
    for entry in entries:
        if entry.endswith(".in"):
            name = entry
            break
    with open(os.path.join(in_dir, name), "rb") as fh:
        data = fh.read()
    answers = [str(solve(chunk)) for chunk in data.split(b"\n\n")]
    os.makedirs(out_dir, exist_ok=True)
    out_name = name[:-3] + ".out" if name.endswith(".in") else name + ".out"
    with open(os.path.join(out_dir, out_name), "wb") as fh:
        fh.write(("\n".join(answers) + "\n").encode())


if __name__ == "__main__":
    main()
