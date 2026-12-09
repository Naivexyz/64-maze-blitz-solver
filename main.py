#!/usr/bin/env python3
"""64-Maze Blitz: fastest Python solver.

Reads a batch of 2D grid mazes and prints, one line per maze, the minimum
number of 4-directional steps from 'S' to 'E' (-1 if unreachable).

Input (stdin, or argv[1] as a file):
    T                  1..64
    R C                2 <= R, C <= 120, per maze
    R lines of C chars ('.', '#', 'S', 'E')

Output (stdout, or argv[2] as a file): one integer per maze.

Speed design (pure stdlib, no third-party deps):
  * Fast path: the whole grid is one Python big int, one bit per cell,
    with a wall padding column on both sides of every row (stride
    W = C + 2).  A BFS layer is then a handful of C-level bigint
    shifts/ands:
        next = ((f<<1) | (f>>1) | (f<<W) | (f>>W)) & unvisited
    The padding columns are never in `open`, so horizontal shifts can
    never leak into a neighbouring row -- no extra masks are needed.
    Rows are parsed with bytes.translate + int(..., 2), both C-level.
  * A wall-free maze is answered in O(1) with the Manhattan distance.
  * Long thin corridors make bitset BFS slow (cost per layer is O(grid)
    while the frontier is tiny), so if the layer count passes
    max(200, 2*(R+C)) we fall back to a bidirectional deque BFS on a
    flat padded bytearray.  The fallback expands one layer per side per
    round and returns the smallest meeting distance found in a round,
    which is provably the shortest path for alternating level BFS.
"""

import sys


def _bidir(grid, w, s, e):
    """Bidirectional BFS on a flat padded grid.

    Grid bytes double as visit markers: 0 = wall, 1 = open/unvisited,
    2 = visited from S, 3 = visited from E.  Expands one layer per side
    per round; returns the smallest meeting distance seen in the first
    round where the searches meet, or -1.
    """
    da = [-1] * len(grid)
    db = [-1] * len(grid)
    da[s] = 0
    db[e] = 0
    grid[s] = 2
    grid[e] = 3
    qa = [s]
    qb = [e]
    ha = hb = 0
    qa_ap = qa.append
    qb_ap = qb.append
    wm = w
    while ha < len(qa) and hb < len(qb):
        best = -1
        end = len(qa)
        while ha < end:
            cur = qa[ha]
            ha += 1
            d = da[cur] + 1
            nb = cur - 1
            v = grid[nb]
            if v == 1:
                grid[nb] = 2
                da[nb] = d
                qa_ap(nb)
            elif v == 3:
                tot = d + db[nb]
                if best < 0 or tot < best:
                    best = tot
            nb = cur + 1
            v = grid[nb]
            if v == 1:
                grid[nb] = 2
                da[nb] = d
                qa_ap(nb)
            elif v == 3:
                tot = d + db[nb]
                if best < 0 or tot < best:
                    best = tot
            nb = cur - wm
            v = grid[nb]
            if v == 1:
                grid[nb] = 2
                da[nb] = d
                qa_ap(nb)
            elif v == 3:
                tot = d + db[nb]
                if best < 0 or tot < best:
                    best = tot
            nb = cur + wm
            v = grid[nb]
            if v == 1:
                grid[nb] = 2
                da[nb] = d
                qa_ap(nb)
            elif v == 3:
                tot = d + db[nb]
                if best < 0 or tot < best:
                    best = tot
        end = len(qb)
        while hb < end:
            cur = qb[hb]
            hb += 1
            d = db[cur] + 1
            nb = cur - 1
            v = grid[nb]
            if v == 1:
                grid[nb] = 3
                db[nb] = d
                qb_ap(nb)
            elif v == 2:
                tot = d + da[nb]
                if best < 0 or tot < best:
                    best = tot
            nb = cur + 1
            v = grid[nb]
            if v == 1:
                grid[nb] = 3
                db[nb] = d
                qb_ap(nb)
            elif v == 2:
                tot = d + da[nb]
                if best < 0 or tot < best:
                    best = tot
            nb = cur - wm
            v = grid[nb]
            if v == 1:
                grid[nb] = 3
                db[nb] = d
                qb_ap(nb)
            elif v == 2:
                tot = d + da[nb]
                if best < 0 or tot < best:
                    best = tot
            nb = cur + wm
            v = grid[nb]
            if v == 1:
                grid[nb] = 3
                db[nb] = d
                qb_ap(nb)
            elif v == 2:
                tot = d + da[nb]
                if best < 0 or tot < best:
                    best = tot
        if best >= 0:
            return best
    return -1


def solve(data):
    toks = data.split()
    if not toks:
        return ""
    t = int(toks[0])
    idx = 1
    out = []
    # '.' -> 1 (open), '#' -> 0 (wall), 'S'/'E' -> 1 (open)
    tr = bytes.maketrans(b".#SE", b"1011")
    # Grid bytes for the fallback: '.'/'S'/'E' -> 1, '#' -> 0.
    tr_grid = bytes.maketrans(b".#SE", b"\x01\x00\x01\x01")
    for _ in range(t):
        r = int(toks[idx])
        c = int(toks[idx + 1])
        idx += 2
        w = c + 2
        open_mask = 0
        full_mask = 0
        row_bits = ((1 << c) - 1) << 1  # all real cells of one padded row
        s_bit = e_bit = -1
        s_pos = e_pos = -1
        rows = toks[idx:idx + r]
        idx += r
        for rr in range(r):
            row = rows[rr]
            # Padded row as bits: leading/trailing '0' are the wall pads.
            # int(s, 2) puts the leftmost char at the highest bit, so
            # column k lands on bit (w - k - 2) of the row.
            open_mask |= (int(row.translate(tr), 2) << 1) << (rr * w)
            full_mask |= row_bits << (rr * w)
            j = row.find(b"S")
            if j >= 0:
                s_bit = rr * w + (w - j - 2)
                s_pos = rr * w + j + 1
            j = row.find(b"E")
            if j >= 0:
                e_bit = rr * w + (w - j - 2)
                e_pos = rr * w + j + 1

        # No walls at all: shortest path is the Manhattan distance.
        if open_mask == full_mask:
            sr, sc = divmod(s_bit, w)
            er, ec = divmod(e_bit, w)
            out.append(str(abs(sr - er) + abs(sc - ec)))
            continue

        target = 1 << e_bit
        f = 1 << s_bit
        unvisited = open_mask ^ f
        dist = 0
        ans = -1
        cap = 2 * (r + c)
        if cap < 200:
            cap = 200
        thin48 = False
        while f:
            nf = ((f << 1) | (f >> 1) | (f << w) | (f >> w)) & unvisited
            if not nf:
                break
            dist += 1
            if nf & target:
                ans = dist
                break
            unvisited ^= nf
            f = nf
            if dist == 48:
                thin48 = nf.bit_count() < 24
            elif dist == 96:
                if thin48 and nf.bit_count() < 24:
                    dist = cap  # thin corridor: switch to deque BFS below
            if dist >= cap:
                # Long thin corridor: bitset layers are too slow here.
                # Rebuild the flat padded grid (pad rows top/bottom and
                # pad columns left/right, so neighbours never leave the
                # array) and finish with the bidirectional deque BFS.
                grid = bytearray((r + 2) * w)
                for rr in range(r):
                    base = (rr + 1) * w + 1
                    grid[base:base + c] = rows[rr].translate(tr_grid)
                ans = _bidir(grid, w, s_pos + w, e_pos + w)
                break
        out.append(str(ans))
    return "\n".join(out) + "\n"


def main():
    argv = sys.argv
    if len(argv) > 1:
        with open(argv[1], "rb") as fh:
            data = fh.read()
    else:
        data = sys.stdin.buffer.read()
    result = solve(data)
    if len(argv) > 2:
        with open(argv[2], "w") as fh:
            fh.write(result)
    else:
        sys.stdout.write(result)


if __name__ == "__main__":
    main()
