import sys


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    q = int(data[1])
    p = 2
    INF = 1 << 40
    NINF = -INF

    size = 1
    while size < n:
        size <<= 1
    mn = [INF] * (2 * size)
    mx = [NINF] * (2 * size)
    for i in range(n):
        v = int(data[p + i])
        if v != -1:  # -1 is a wildcard; any other value is fixed
            mn[size + i] = v
            mx[size + i] = v
    p += n
    for i in range(size - 1, 0, -1):
        a = 2 * i
        b = a + 1
        mn[i] = mn[a] if mn[a] < mn[b] else mn[b]
        mx[i] = mx[a] if mx[a] > mx[b] else mx[b]

    out = []
    for _ in range(q):
        t = data[p]
        if t == b"1":
            i = int(data[p + 1]) - 1 + size
            v = int(data[p + 2])
            p += 3
            if v == -1:
                mn[i] = INF
                mx[i] = NINF
            else:
                mn[i] = v
                mx[i] = v
            i >>= 1
            while i:
                a = i << 1
                x = mn[a]
                y = mn[a | 1]
                nm = x if x < y else y
                x = mx[a]
                y = mx[a | 1]
                nx = x if x > y else y
                if mn[i] == nm and mx[i] == nx:
                    break  # ancestors unchanged
                mn[i] = nm
                mx[i] = nx
                i >>= 1
        else:
            l = int(data[p + 1]) - 1 + size
            r = int(data[p + 2]) + size  # half-open [l, r)
            p += 3
            lo = INF
            hi = NINF
            while l < r:
                if l & 1:
                    if mn[l] < lo:
                        lo = mn[l]
                    if mx[l] > hi:
                        hi = mx[l]
                    l += 1
                if r & 1:
                    r -= 1
                    if mn[r] < lo:
                        lo = mn[r]
                    if mx[r] > hi:
                        hi = mx[r]
                l >>= 1
                r >>= 1
            if hi == NINF:
                out.append("Yes")  # no fixed value in the range
            elif lo == hi and lo > 0:
                out.append("Yes")
            else:
                out.append("No")
    sys.stdout.write("\n".join(out) + ("\n" if out else ""))


main()
