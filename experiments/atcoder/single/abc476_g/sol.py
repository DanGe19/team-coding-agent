import sys
import numpy as np

# Reduction: a value class must be a subsequence with strictly increasing popcount.
# Minimal number of classes = length of the longest weakly decreasing subsequence of
# popcount(i) for i in [L, R]  (Dilworth / Greene).
#
# We compute it by splitting [L, R] into aligned blocks {x : prefix fixed, low k bits free},
# whose popcount sequence is p + popcount(y), y in [0, 2^k), and composing per-block
# max-plus transfer tables over "bound" states s (0..60; s = last value taken, 60 = none).

V = 61          # states / popcount values 0..60
KID = 61        # slot for identity block
NEG = -4 * 10 ** 18
KMAX = 61       # k in 0..60
PMAX = 62       # p in 0..61


def build_tables():
    H = np.full((KMAX + 1, PMAX, V, V), NEG, dtype=np.int64)
    # identity slot
    for s in range(V):
        H[KID, 0, s, s] = 0
    # k = 0 : single element with value p
    for p in range(PMAX):
        for s in range(V):
            H[0, p, s, s] = 0
            if p < V and p <= s:
                H[0, p, s, p] = max(H[0, p, s, p], 1)
    for k in range(1, KMAX):
        A = H[k - 1, :PMAX - 1]          # p = 0..PMAX-2
        Bm = H[k - 1, 1:PMAX]            # p+1
        # C[p,s,t] = max_u A[p,s,u] + Bm[p,u,t]
        C = (A[:, :, :, None] + Bm[:, None, :, :]).max(axis=2)
        C = np.maximum(C, NEG)
        H[k, :PMAX - 1] = C
    return H


def main():
    data = sys.stdin.buffer.read().split()
    T = int(data[0])
    Ls = []
    Rs = []
    for i in range(T):
        Ls.append(int(data[1 + 2 * i]))
        Rs.append(int(data[2 + 2 * i]))

    H = build_tables()

    # decompose each [L, R] into aligned blocks (k, p)
    blocks = []
    maxb = 0
    for L, R in zip(Ls, Rs):
        bl = []
        x = L
        end = R + 1
        while x < end:
            # largest k with x % 2^k == 0 and x + 2^k <= end
            k = 0
            while True:
                nk = k + 1
                if nk > 61:
                    break
                if x & ((1 << nk) - 1):
                    break
                if x + (1 << nk) > end:
                    break
                k = nk
            p = bin(x).count('1')
            bl.append((k, p))
            x += 1 << k
        blocks.append(bl)
        if len(bl) > maxb:
            maxb = len(bl)

    out = []
    CH = 400
    for c0 in range(0, T, CH):
        cs = range(c0, min(T, c0 + CH))
        n = len(cs)
        ks = np.full((n, maxb), KID, dtype=np.int64)
        ps = np.zeros((n, maxb), dtype=np.int64)
        for r, ti in enumerate(cs):
            bl = blocks[ti]
            for j, (k, p) in enumerate(bl):
                ks[r, j] = k
                ps[r, j] = p
        D = np.full((n, V), NEG, dtype=np.int64)
        D[:, V - 1] = 0
        for j in range(maxb):
            Hs = H[ks[:, j], ps[:, j]]           # (n, V, V)
            Dn = (D[:, :, None] + Hs).max(axis=1)
            D = np.maximum(Dn, NEG)
        ans = D.max(axis=1)
        out.extend(int(v) for v in ans)

    sys.stdout.write("\n".join(map(str, out)) + "\n")


main()
