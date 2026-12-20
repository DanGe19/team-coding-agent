import sys


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    m = int(data[1])
    p = [0] * (n + 1)
    for i in range(n):
        p[i + 1] = int(data[2 + i])
    INF = n + 5
    size = 1
    while size < n + 2:
        size *= 2
    mn = [INF] * (2 * size)
    mx = [-INF] * (2 * size)
    pos = [0] * (n + 1)
    for i in range(1, n + 1):
        v = p[i]
        mn[size + i] = v
        mx[size + i] = v
        pos[v] = i
    for i in range(size - 1, 0, -1):
        a = mn[2 * i]
        b = mn[2 * i + 1]
        mn[i] = a if a < b else b
        a = mx[2 * i]
        b = mx[2 * i + 1]
        mx[i] = a if a > b else b
    idx = 2 + n
    for _ in range(m):
        l = int(data[idx]) + size
        r = int(data[idx + 1]) + size + 1
        idx += 2
        a = INF
        b = -INF
        while l < r:
            if l & 1:
                if mn[l] < a:
                    a = mn[l]
                if mx[l] > b:
                    b = mx[l]
                l += 1
            if r & 1:
                r -= 1
                if mn[r] < a:
                    a = mn[r]
                if mx[r] > b:
                    b = mx[r]
            l >>= 1
            r >>= 1
        P = pos[a]
        Q = pos[b]
        pos[a] = Q
        pos[b] = P
        p[P] = b
        p[Q] = a
        # leaf P: a -> b ; leaf Q: b -> a (both trees, combined walk, early exit)
        for leaf, nv in ((P, b), (Q, a)):
            i = size + leaf
            mn[i] = nv
            mx[i] = nv
            i >>= 1
            while i:
                x = mn[2 * i]
                y = mn[2 * i + 1]
                v1 = x if x < y else y
                x = mx[2 * i]
                y = mx[2 * i + 1]
                v2 = x if x > y else y
                if mn[i] == v1 and mx[i] == v2:
                    break
                mn[i] = v1
                mx[i] = v2
                i >>= 1
    sys.stdout.write(" ".join(map(str, p[1:])) + "\n")


main()
