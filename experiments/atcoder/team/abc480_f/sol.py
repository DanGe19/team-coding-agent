import sys
import numpy as np


def main():
    data = sys.stdin.read().split()
    n = int(data[0])
    m = int(data[1])
    A = [int(x) for x in data[2:2 + n]]
    S = sum(A)
    T = S // m  # guaranteed integer
    size = 1 << n
    full = size - 1
    sums = np.zeros(size, dtype=np.int64)
    pc = np.zeros(size, dtype=np.int64)
    for i in range(n):
        h = 1 << i
        sums[h:2 * h] = sums[0:h] + A[i]
        pc[h:2 * h] = pc[0:h] + 1
    good = (sums % T == 0).astype(np.int64)
    good[0] = 0  # the empty set is not a part
    # f[mask] = max number of good nested prefixes along an ordering of mask
    NEG = -(1 << 40)
    f = np.full(size, NEG, dtype=np.int64)
    f[0] = 0
    order = np.argsort(pc, kind='stable')
    pcs = pc[order]
    bounds = np.searchsorted(pcs, np.arange(n + 2))
    for k in range(1, n + 1):
        masks = order[bounds[k]:bounds[k + 1]]
        best = np.full(masks.shape[0], NEG, dtype=np.int64)
        for i in range(n):
            bit = 1 << i
            idx = np.flatnonzero((masks & bit) != 0)
            if idx.size == 0:
                continue
            cand = f[masks[idx] ^ bit]
            best[idx] = np.maximum(best[idx], cand)
        f[masks] = best + good[masks]
    c = int(f[full])
    sys.stdout.write(str(m - c) + '\n')


main()
