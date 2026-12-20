import sys
import numpy as np

MOD = 998244353


def main():
    S, X, Y = sys.stdin.read().split()
    n = len(S)
    lx = len(X)
    ly = len(Y)

    # NFA states (bit indices):
    #   0 : F  (block boundary, last block was X or start) - may start X or Y
    #   1 : A  (block boundary, last block was Y)          - may start X only
    #   2 .. lx     : X partial, k = 1..lx-1 ("k chars of X consumed")
    #   lx+1 .. lx+ly-1 : Y partial, k = 1..ly-1
    def xs(k):
        return 2 + (k - 1)

    def ys(k):
        return 2 + (lx - 1) + (k - 1)

    NS = 2 + (lx - 1) + (ly - 1)
    SIZE = 1 << NS

    def ok(pc, c):
        return pc == "?" or pc == c

    # succ[c][s]: bitmask of successor states when consuming bit c from state s
    succ = {}
    for c in "01":
        arr = [0] * NS
        if ok(X[0], c):
            arr[0] |= 1 << (0 if lx == 1 else xs(1))
            arr[1] |= 1 << (0 if lx == 1 else xs(1))
        if ok(Y[0], c):
            arr[0] |= 1 << (1 if ly == 1 else ys(1))
        for k in range(1, lx):
            if ok(X[k], c):
                nxt = 0 if k + 1 == lx else xs(k + 1)
                arr[xs(k)] |= 1 << nxt
        for k in range(1, ly):
            if ok(Y[k], c):
                nxt = 1 if k + 1 == ly else ys(k + 1)
                arr[ys(k)] |= 1 << nxt
        succ[c] = arr

    # Full transition table over all 2^NS subsets: T[mask] = OR of succ over bits of mask.
    # Built by doubling: masks in [2^b, 2^(b+1)) are masks in [0, 2^b) plus bit b.
    tables = {}
    for c in "01":
        T = np.zeros(SIZE, dtype=np.int64)
        for b in range(NS):
            lo = 1 << b
            T[lo:2 * lo] = T[0:lo] | succ[c][b]
        tables[c] = T

    # DP over subsets of NFA states, dense arrays of size 2^NS
    dm = np.array([1], dtype=np.int64)  # active masks
    dv = np.array([1], dtype=np.int64)  # counts (mod MOD)
    for p in range(n):
        ch = S[p]
        bits = ("0", "1") if ch == "?" else (ch,)
        buf = np.zeros(SIZE, dtype=np.int64)
        for c in bits:
            tg = tables[c][dm]
            keep = tg != 0
            if keep.any():
                np.add.at(buf, tg[keep], dv[keep])
        buf %= MOD
        dm = np.nonzero(buf)[0].astype(np.int64)
        dv = buf[dm]
        if dm.size == 0:
            break

    ans = 0
    for mask, v in zip(dm.tolist(), dv.tolist()):
        if mask & 0b11:  # F or A reached: the last block is complete
            ans += v
    print(ans % MOD)


main()
