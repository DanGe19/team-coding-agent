import sys
import numpy as np

def main():
    data = sys.stdin.read().split()
    H = int(data[0]); W = int(data[1])
    rows = data[2:2 + H]
    grid = np.array([[ch == '.' for ch in r] for r in rows], dtype=bool)
    if grid.size == 0 or not grid.any():
        print(1)
        return
    if H > W:
        grid = grid.T.copy()
        H, W = W, H
    # P[r][c] = last white column <= c in row r, or -1
    idx = np.where(grid, np.arange(W)[None, :], -1)
    P = np.maximum.accumulate(idx, axis=1)
    total = 0
    for r1 in range(H):
        sub = grid[r1:]                       # rows r1..H-1
        colHas = np.logical_or.accumulate(sub, axis=0)   # colHas[r2-r1][c]: column has white in rows r1..r2
        cumCol = np.cumsum(colHas, axis=1)              # inclusive prefix counts
        p1 = P[r1][None, :]
        p2 = P[r1:]
        m = np.minimum(p1, p2)
        valid = colHas & (m >= 0)
        g = np.take_along_axis(cumCol, np.clip(m, 0, None), axis=1)
        total += int(np.where(valid, g, 0).sum())
    print(total + 1)

main()
