import sys
import numpy as np


def count_leq(P, sortedP, c):
    # number of pairs (i<j) with P_i <= P_j + c
    n = len(P)
    v = np.searchsorted(sortedP, P, 'left').astype(np.int64)
    U = np.searchsorted(sortedP, P + c, 'right').astype(np.int64)
    idx = np.arange(n, dtype=np.int64)
    total = 0
    s = 1
    base = n + 1
    while s < n:
        block = idx // (2 * s)
        left = ((idx // s) & 1) == 0
        right = ~left
        lk = np.sort(block[left] * base + v[left])
        rb = block[right]
        hi = np.searchsorted(lk, rb * base + U[right], 'left')
        lo = np.searchsorted(lk, rb * base, 'left')
        total += int((hi - lo).sum())
        s *= 2
    return total


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0]); L = int(data[1]); R = int(data[2])
    A = np.array(data[3:3 + n], dtype=np.int64)
    P = np.zeros(n + 1, dtype=np.int64)
    P[1:] = np.cumsum(A)
    sortedP = np.sort(P)
    # pairs i<j with L <= P_j - P_i <= R
    # P_i <= P_j - L  minus  P_i <= P_j - R - 1
    ans = count_leq(P, sortedP, -L) - count_leq(P, sortedP, -R - 1)
    print(ans)


main()
