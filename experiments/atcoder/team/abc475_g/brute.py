import sys


def main():
    d = sys.stdin.read().split()
    t = int(d[0])
    p = 1
    out = []
    for _ in range(t):
        n = int(d[p]); dd = int(d[p + 1]); p += 2
        dc = [0] * (n + 1)
        for i in range(1, n + 1):
            for j in range(i, n + 1, i):
                dc[j] += 1
        best = -1
        arg = -1
        for y in range(1, n + 1):
            if y % dd == 0:
                continue
            if dc[y] > best:
                best = dc[y]
                arg = y
        out.append(str(arg))
    print("\n".join(out))


main()
