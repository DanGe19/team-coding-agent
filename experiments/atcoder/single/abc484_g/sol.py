import sys

MOD = 998244353


def main():
    data = sys.stdin.read().split()
    S, X, Y = data[0], data[1], data[2]
    lx, ly = len(X), len(Y)
    n = len(S)

    # NFA states (bit positions):
    #   bit 0: F  = at a block boundary, previous block is x (or start)
    #   bit 1: E  = at a block boundary, previous block is y
    #   bit 2 + (i-1) for i in 1..lx-1 : inside an x-block, i chars matched
    #   bit 2 + (lx-1) + (j-1) for j in 1..ly-1 : inside a y-block, j chars matched
    XB = 2
    YB = 2 + (lx - 1)

    def ok(tc, c):
        return tc == '?' or tc == c

    trans_cache = {}

    def step(mask, c):
        key = (mask, c)
        r = trans_cache.get(key)
        if r is not None:
            return r
        res = 0
        cs = '0' if c == 0 else '1'
        # from F or E: start an x-block
        if mask & 3:
            if ok(X[0], cs):
                if lx == 1:
                    res |= 1  # back to F
                else:
                    res |= 1 << (XB + 0)
        # from F only: start a y-block
        if mask & 1:
            if ok(Y[0], cs):
                if ly == 1:
                    res |= 2  # E
                else:
                    res |= 1 << (YB + 0)
        for i in range(1, lx):
            if mask >> (XB + i - 1) & 1:
                if ok(X[i], cs):
                    if i + 1 == lx:
                        res |= 1
                    else:
                        res |= 1 << (XB + i)
        for j in range(1, ly):
            if mask >> (YB + j - 1) & 1:
                if ok(Y[j], cs):
                    if j + 1 == ly:
                        res |= 2
                    else:
                        res |= 1 << (YB + j)
        trans_cache[key] = res
        return res

    dp = {1: 1}  # mask with only F
    for p in range(n):
        ch = S[p]
        opts = (0, 1) if ch == '?' else ((0,) if ch == '0' else (1,))
        ndp = {}
        for mask, cnt in dp.items():
            for c in opts:
                nm = step(mask, c)
                if nm:
                    ndp[nm] = (ndp.get(nm, 0) + cnt) % MOD
        dp = ndp
    ans = 0
    for mask, cnt in dp.items():
        if mask & 3:
            ans = (ans + cnt) % MOD
    print(ans)


main()
