import sys

def solve(n, A):
    # Sweep the left end l from n down to 1, keeping the step function r -> mex(l..r).
    # f[w] = first position >= l holding value w (n+1 if none).
    # mex(l, r) = min{w : f[w] > r}.  Adding A_l = v sets f[v] = l, which only changes
    # the r-range [max(l, max_{w<v} f[w]), f_old[v]-1] whose value was v; that range is
    # split into pieces with values w > v found by a max segment tree descent.
    SZ = 1
    while SZ < n + 2:
        SZ *= 2
    INF = n + 1
    tree = [INF] * (2 * SZ)
    f = [INF] * SZ
    T = 0          # sum over r of mex(l, r)
    total = 0
    for l in range(n, 0, -1):
        v = A[l - 1]
        fold = f[v]
        M = 0
        if v > 0:
            lo = SZ; h = v + SZ
            while lo < h:
                if lo & 1:
                    if tree[lo] > M:
                        M = tree[lo]
                    lo += 1
                if h & 1:
                    h -= 1
                    if tree[h] > M:
                        M = tree[h]
                lo >>= 1; h >>= 1
        a = l if l > M else M
        b = fold - 1
        if a <= b:
            cur = a
            start = v + 1 + SZ
            while cur <= b:
                i = start
                while tree[i] <= cur:
                    while i & 1:
                        i >>= 1
                    i += 1
                while i < SZ:
                    i <<= 1
                    if tree[i] <= cur:
                        i += 1
                w = i - SZ
                end = f[w] - 1
                if end > b:
                    end = b
                T += (w - v) * (end - cur + 1)
                cur = end + 1
        f[v] = l
        i = v + SZ
        tree[i] = l
        i >>= 1
        while i:
            x = tree[2 * i]; y = tree[2 * i + 1]
            nv = x if x > y else y
            if tree[i] == nv:
                break
            tree[i] = nv
            i >>= 1
        total += T
    return total

def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    A = [int(x) for x in data[1:1 + n]]
    print(solve(n, A))

main()
