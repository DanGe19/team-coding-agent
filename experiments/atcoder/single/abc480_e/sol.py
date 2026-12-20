import sys

import numpy as np


def int_kth_root(n, k):
    r = int(round(n ** (1.0 / k)))
    if r < 1:
        r = 1
    while r > 1 and r ** k > n:
        r -= 1
    while (r + 1) ** k <= n:
        r += 1
    return r


def count_for_k(N, k):
    """Number of (a, d), a >= 1, d >= 1, with prod_{i<k} (a + i d) <= N."""
    amax = int_kth_root(N, k)
    if amax < 1:
        return 0
    a = np.arange(1, amax + 1, dtype=np.int64)
    af = a.astype(np.float64)
    # d is at most about N^(1/(k-1)); hi is guaranteed to fail the predicate
    dh = int(N ** (1.0 / (k - 1))) + 2
    lo = np.zeros(amax, dtype=np.int64)  # predicate true (d = 0, a^k <= N)
    hi = np.full(amax, dh, dtype=np.int64)  # predicate false

    def pred(mid):
        midf = mid.astype(np.float64)
        pf = np.ones(amax, dtype=np.float64)
        for i in range(k):
            pf *= af + i * midf
        small = pf <= 2.0e18
        exact = np.ones(amax, dtype=np.int64)
        for i in range(k):
            exact *= a + i * mid  # wraps only where `small` is False, masked below
        return small & (exact <= N)

    while True:
        gap = hi - lo
        if not np.any(gap > 1):
            break
        mid = (lo + hi) // 2
        ok = pred(mid)
        lo = np.where(ok, mid, lo)
        hi = np.where(ok, hi, mid)
    return int(lo.sum())


def main():
    N = int(sys.stdin.read().split()[0])
    total = 0
    k = 3
    fact = 6  # 3!
    while fact <= N:
        total += count_for_k(N, k)
        k += 1
        fact *= k
    print(total)


main()
