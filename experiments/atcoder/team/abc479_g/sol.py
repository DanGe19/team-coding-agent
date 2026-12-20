import sys
import numpy as np
from math import gcd

K = 10 ** 12  # exact ordering key for fractions b/a with |a|,|b| <= 1e6


def family_min(a, b):
    """min over s in [-1,1] of sum_i |a_i*s - b_i|, returned as (num, den), den > 0."""
    mask = a != 0
    aa = a[mask]
    bb = b[mask]
    if aa.size == 0:
        return int(np.abs(b).sum()), 1
    w = np.abs(aa)
    keys = (bb * K) // aa  # floor(b/a * K): exact order of fractions b/a
    order = np.argsort(keys, kind='stable')
    cw = np.cumsum(w[order])
    W = int(cw[-1])
    idx = int(np.argmax(2 * cw >= W))  # first index with prefix weight >= W/2
    j = order[idx]
    A0 = int(aa[j])
    B0 = int(bb[j])
    if A0 < 0:
        u0, v0 = -B0, -A0
    else:
        u0, v0 = B0, A0
    # clamp the weighted median m = u0/v0 into [-1, 1]
    if u0 > v0:
        u, v = 1, 1
    elif u0 < -v0:
        u, v = -1, 1
    else:
        u, v = u0, v0
    num = int(np.abs(a * u - b * v).sum())
    return num, v


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    A = np.array(data[1:1 + n], dtype=np.int64)
    B = np.array(data[1 + n:1 + 2 * n], dtype=np.int64)
    # family 1: direction (1, s): cost sum |A s - B|
    n1, d1 = family_min(A, B)
    # family 2: direction (t, 1): cost sum |A - B t| = sum |B t - A|
    n2, d2 = family_min(B, A)
    if n1 * d2 <= n2 * d1:
        p, q = n1, d1
    else:
        p, q = n2, d2
    g = gcd(p, q)
    p //= g
    q //= g
    sys.stdout.write('%d %d\n' % (p, q))


main()
