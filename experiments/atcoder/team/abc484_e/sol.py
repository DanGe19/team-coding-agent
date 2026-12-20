import sys
import numpy as np


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    L = int(data[1])
    R = int(data[2])
    A = np.array(list(map(int, data[3:3 + n])), dtype=np.int64)

    # prefix sums P_0..P_n (|P| <= 3e17, fits in int64)
    P = np.zeros(n + 1, dtype=np.int64)
    np.cumsum(A, out=P[1:])

    # compress prefix sums to ranks (ties share a rank)
    uniq = np.unique(P)
    idx = np.searchsorted(uniq, P, side="left").astype(np.int64)  # rank of P_i
    # P_i <= t  <=>  idx_i < f(t), f(t) = #uniq values <= t
    g1 = np.searchsorted(uniq, P - np.int64(L), side="right").astype(np.int64)
    g2 = np.searchsorted(uniq, P - np.int64(R) - 1, side="right").astype(np.int64)

    # pad to a power of two; pad values never count (they are >= every query)
    m = 1
    while m < n + 1:
        m <<= 1
    pad_val = n + 2
    OFF = n + 5
    vals = np.full(m, pad_val, dtype=np.int64)
    vals[: n + 1] = idx
    q1 = np.zeros(m, dtype=np.int64)
    q2 = np.zeros(m, dtype=np.int64)
    q1[: n + 1] = g1
    q2[: n + 1] = g2

    total = 0
    w = 1
    while w < m:
        blocks = m // (2 * w)
        Ar = vals.reshape(blocks, 2, w)
        left = np.sort(Ar[:, 0, :], axis=1)
        pid = np.arange(blocks, dtype=np.int64)[:, None]
        keys = (pid * OFF + left).ravel()
        base = (pid * w)  # start offset of each pair's left block in keys
        r1 = q1.reshape(blocks, 2, w)[:, 1, :]
        r2 = q2.reshape(blocks, 2, w)[:, 1, :]
        c1 = np.searchsorted(keys, (pid * OFF + r1).ravel(), side="left").reshape(blocks, w) - base
        c2 = np.searchsorted(keys, (pid * OFF + r2).ravel(), side="left").reshape(blocks, w) - base
        total += int(c1.sum()) - int(c2.sum())
        w <<= 1

    sys.stdout.write(str(total) + "\n")


main()
