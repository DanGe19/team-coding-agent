import sys
import numpy as np


def count_inversions(a):
    # a: int64 numpy array, a permutation of 0..n-1
    n = a.shape[0]
    total = 0
    bits = max(1, int(n).bit_length())
    for k in range(bits):
        key = a >> (k + 1)
        bit = (a >> k) & 1
        order = np.argsort(key, kind='stable')
        kk = key[order]
        bb = bit[order]
        newgrp = np.empty(n, dtype=bool)
        newgrp[0] = True
        newgrp[1:] = kk[1:] != kk[:-1]
        starts = np.flatnonzero(newgrp)
        gid = np.cumsum(newgrp) - 1
        cs = np.cumsum(bb)
        excl = cs - bb
        base = excl[starts][gid]
        ones_before = excl - base
        total += int(ones_before[bb == 0].sum())
    return total


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    S = np.array(data[1:1 + n], dtype=np.int64)
    T = np.array(data[1 + n:1 + 2 * n], dtype=np.int64)
    # rank of each person in S-order and T-order (0-based, values distinct)
    oS = np.argsort(S, kind='stable')
    rS = np.empty(n, dtype=np.int64)
    rS[oS] = np.arange(n, dtype=np.int64)
    oT = np.argsort(T, kind='stable')
    rT = np.empty(n, dtype=np.int64)
    rT[oT] = np.arange(n, dtype=np.int64)
    # inversions of the permutation: T-ranks listed in S-order
    seq = rT[oS]
    K = count_inversions(seq)
    e = (T - S) - (rT - rS)
    ans = K + int(np.abs(e).sum())
    sys.stdout.write(str(ans) + '\n')


main()
