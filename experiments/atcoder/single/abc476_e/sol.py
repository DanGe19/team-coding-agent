import sys


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    m = int(data[1])
    P = [0] * (n + 1)
    for i in range(n):
        P[i + 1] = int(data[2 + i])
    pos = [0] * (n + 2)
    for i in range(1, n + 1):
        pos[P[i]] = i
    size = 1
    while size < n + 1:
        size *= 2
    INF = n + 1
    mn = [INF] * (2 * size)
    mx = [0] * (2 * size)
    for i in range(1, n + 1):
        mn[size + i] = P[i]
        mx[size + i] = P[i]
    for i in range(size - 1, 0, -1):
        a = mn[2 * i]
        b = mn[2 * i + 1]
        mn[i] = a if a < b else b
        a = mx[2 * i]
        b = mx[2 * i + 1]
        mx[i] = a if a > b else b

    idx = 2 + n
    for _ in range(m):
        l = int(data[idx]); r = int(data[idx + 1]); idx += 2
        lo = l + size
        hi = r + size + 1
        vmin = INF
        vmax = 0
        while lo < hi:
            if lo & 1:
                if mn[lo] < vmin:
                    vmin = mn[lo]
                if mx[lo] > vmax:
                    vmax = mx[lo]
                lo += 1
            if hi & 1:
                hi -= 1
                if mn[hi] < vmin:
                    vmin = mn[hi]
                if mx[hi] > vmax:
                    vmax = mx[hi]
            lo >>= 1
            hi >>= 1
        a = pos[vmin]
        b = pos[vmax]
        P[a], P[b] = P[b], P[a]
        pos[P[a]] = a
        pos[P[b]] = b
        for p in (a, b):
            i = p + size
            mn[i] = P[p]
            mx[i] = P[p]
            i >>= 1
            while i:
                x = mn[2 * i]
                y = mn[2 * i + 1]
                mn[i] = x if x < y else y
                x = mx[2 * i]
                y = mx[2 * i + 1]
                mx[i] = x if x > y else y
                i >>= 1

    sys.stdout.write(" ".join(map(str, P[1:])) + "\n")


main()
