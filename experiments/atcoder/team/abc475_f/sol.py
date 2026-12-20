import sys
import numpy as np


def count_tight(wh):
    """wh: bool array H x W (True = white), H <= W assumed for speed.
    Counts rectangles whose four sides each contain a white cell of the rectangle."""
    H, W = wh.shape
    BIG = W  # sentinel meaning "no position"
    ar = np.arange(W, dtype=np.int32)
    total = 0
    for r1 in range(H):
        A = wh[r1]
        if not A.any():
            continue
        sub = wh[r1:]  # rows r1..H-1; index k -> row r1 + k
        h = sub.shape[0]
        # nextA[c] = smallest a >= c with A[a], or BIG
        idxA = np.where(A, ar, BIG)
        nextA = np.minimum.accumulate(idxA[::-1])[::-1]
        # C[k][c] = column c has a white within rows r1..r1+k
        C = np.logical_or.accumulate(sub, axis=0)
        # B = row r1+k whites; nextB[k][c] = smallest b >= c with B[k][b], or BIG
        idxB = np.where(sub, ar[None, :], BIG)
        nextB = np.minimum.accumulate(idxB[:, ::-1], axis=1)[:, ::-1]
        need = np.maximum(nextA[None, :], nextB)  # values in [0, BIG]
        # suffix counts of C, padded so that index BIG -> 0
        cs = np.zeros((h, W + 1), dtype=np.int32)
        cs[:, :W] = np.cumsum(C[:, ::-1], axis=1, dtype=np.int32)[:, ::-1]
        vals = np.take_along_axis(cs, need, axis=1)
        valid = C & (need < BIG)
        total += int(vals[valid].sum(dtype=np.int64))
    return total


def main():
    data = sys.stdin.read().split()
    H = int(data[0])
    W = int(data[1])
    rows = data[2:2 + H]
    g = np.array([[1 if ch == '.' else 0 for ch in row] for row in rows], dtype=np.uint8).astype(bool)
    if H > W:
        g = g.T.copy()
    tight = count_tight(g)
    print(tight + 1)


main()
