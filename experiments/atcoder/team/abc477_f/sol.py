import sys
import numpy as np

BIG = 1 << 20


def build(keys, values, n, levels_count):
    # Index structure over rows 0..n-1: for each power-of-two block level k, points
    # grouped by block id (i >> k), sorted by key inside the block.
    idx = np.arange(n, dtype=np.int64)
    ones = np.ones(n, dtype=np.int64)
    out = []
    for k in range(levels_count):
        blk = idx >> k
        comb = blk * BIG + keys
        order = np.argsort(comb, kind="stable")
        sc = comb[order]
        cnts = np.bincount(blk, minlength=(n >> k) + 2)
        start = np.concatenate(([0], np.cumsum(cnts)))
        cums = []
        for w in (ones, values):
            cums.append(np.concatenate(([0], np.cumsum(w[order]))))
        out.append((sc, start, cums))
    return out


def dom2(levels, P, thr):
    # returns (count, sum of values) over rows i < P (0-based) whose key <= thr
    cnt = np.zeros(P.shape[0], dtype=np.int64)
    val = np.zeros(P.shape[0], dtype=np.int64)
    for k, (sc, start, cums) in enumerate(levels):
        sel = np.nonzero((P >> k) & 1)[0]
        if sel.size == 0:
            continue
        b = (P[sel] >> k) - 1
        lo = start[b]
        hi = np.searchsorted(sc, b * BIG + thr[sel], side="right")
        c0, c1 = cums
        cnt[sel] += c0[hi] - c0[lo]
        val[sel] += c1[hi] - c1[lo]
    return cnt, val


def main():
    data = np.array(sys.stdin.buffer.read().split(), dtype=np.int64)
    n = int(data[0])
    m = int(data[1])
    q = int(data[2])
    rows = data[3:3 + 2 * n]
    L = rows[0::2].copy()
    R = rows[1::2].copy()
    qs = data[3 + 2 * n:3 + 2 * n + 4 * q].reshape(q, 4)
    A = qs[:, 0]
    B = qs[:, 1]
    C = qs[:, 2]
    D = qs[:, 3]
    levels_count = max(1, n.bit_length() + 1)
    S1 = build(L + 1, L, n, levels_count)
    S2 = build(R + 1, R, n, levels_count)
    # evaluation list: part(P, x) for P in {B, A-1}, x in {D, C-1}
    P_all = np.concatenate([B, A - 1, B, A - 1])
    x_all = np.concatenate([D, D, C - 1, C - 1])
    sign = np.concatenate([np.ones(q, np.int64), -np.ones(q, np.int64),
                           -np.ones(q, np.int64), np.ones(q, np.int64)])
    c1, s1 = dom2(S1, P_all, x_all + 1)
    c2, s2 = dom2(S2, P_all, x_all)
    part = (x_all + 1) * c1 - s1 - (x_all * c2 - s2)
    ans = sign * part
    res = ans[:q] + ans[q:2 * q] + ans[2 * q:3 * q] + ans[3 * q:]
    sys.stdout.write("\n".join(map(str, res.tolist())) + "\n")


main()
