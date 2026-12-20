import sys
import numpy as np


def kth_root_floor(n, k):
    r = int(round(n ** (1.0 / k)))
    while r > 0 and r ** k > n:
        r -= 1
    while (r + 1) ** k <= n:
        r += 1
    return r


def main():
    N = int(sys.stdin.read().split()[0])
    total = 0
    k = 3
    fact = 6  # k! is the minimum product of k terms
    while fact <= N:
        R = kth_root_floor(N, k)
        if R >= 1:
            a = np.arange(1, R + 1, dtype=np.int64)
            # valid d satisfies a*(a+d)^(k-1) <= N
            x = (float(N) / a.astype(np.float64)) ** (1.0 / (k - 1))
            hi = np.floor(x).astype(np.int64) + 2
            lo = np.zeros(R, dtype=np.int64)
            NN = np.int64(N)
            while True:
                active = lo < hi
                if not active.any():
                    break
                mid = (lo + hi + 1) // 2
                q = np.full(R, NN, dtype=np.int64)
                for j in range(k):
                    q = q // (a + j * mid)  # floor(N / prod) without overflow
                ok = q >= 1  # prod <= N
                lo = np.where(active & ok, mid, lo)
                hi = np.where(active & ~ok, mid - 1, hi)
            total += int(lo.sum())
        k += 1
        fact *= k
    sys.stdout.write(str(total) + '\n')


main()
