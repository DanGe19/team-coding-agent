import sys


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    A = [int(x) for x in data[1:1 + n]]
    SZ = 1
    while SZ < n + 2:
        SZ <<= 1
    tree = [0] * (2 * SZ)   # tree[SZ + v] = last occurrence of value v (0 if none)
    last = [0] * (n + 2)
    blocks = {}             # value -> [lo, hi] (positions l with mex(l, r) = value)
    S = 0
    ans = 0
    for r in range(1, n + 1):
        b0 = blocks.get(0)
        if b0 is not None:
            b0[1] = r
        else:
            blocks[0] = [r, r]
        a = A[r - 1]
        last[a] = r
        i = a + SZ
        tree[i] = r
        i >>= 1
        while i:
            l = tree[2 * i]
            rr = tree[2 * i + 1]
            nv = l if l < rr else rr
            if tree[i] == nv:
                break
            tree[i] = nv
            i >>= 1
        blk = blocks.pop(a, None)
        if blk is not None:
            x, y = blk
            S -= a * (y - x + 1)
            cur = y
            while cur >= x:
                i = a + 1 + SZ
                while tree[i] >= cur:
                    while i & 1:
                        i >>= 1
                    i += 1
                while i < SZ:
                    i <<= 1
                    if tree[i] >= cur:
                        i += 1
                v = i - SZ
                lv = last[v]
                start = lv + 1 if lv + 1 > x else x
                ex = blocks.get(v)
                if ex is not None:
                    ex[1] = cur
                else:
                    blocks[v] = [start, cur]
                S += v * (cur - start + 1)
                cur = lv
        ans += S
    sys.stdout.write(str(ans) + "\n")


main()
