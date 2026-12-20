import sys

import numpy as np


def main():
    data = sys.stdin.read().split()
    n, m = int(data[0]), int(data[1])
    A = [int(x) for x in data[2:2 + n]]
    S = sum(A)
    T = S // m  # each person must receive exactly T

    # Reduction: cuts = M - K, where K is the maximum number of groups into which the
    # cakes can be partitioned so that every group has total divisible by T.
    # K = max over orderings of the number of prefixes whose sum is divisible by T.
    full = 1 << n
    sums = np.zeros(full, dtype=np.int64)
    for i in range(n):
        sums[1 << i: 1 << (i + 1)] = sums[0: 1 << i] + A[i]
    good = (sums % T == 0).astype(np.int64)
    good[0] = 0

    masks = np.arange(full, dtype=np.int64)
    pc = np.zeros(full, dtype=np.int64)
    for i in range(n):
        pc += (masks >> i) & 1
    order = np.argsort(pc, kind="stable")
    counts = np.bincount(pc, minlength=n + 1)
    starts = np.concatenate(([0], np.cumsum(counts)))

    g = np.zeros(full, dtype=np.int64)
    for p in range(1, n + 1):
        idx = order[starts[p]: starts[p + 1]]
        best = np.zeros(idx.shape[0], dtype=np.int64)
        for i in range(n):
            has = ((idx >> i) & 1) == 1
            sub = idx[has] ^ (1 << i)
            cand = g[sub]
            best[has] = np.maximum(best[has], cand)
        g[idx] = best + good[idx]

    K = int(g[full - 1])
    print(m - K)


main()
