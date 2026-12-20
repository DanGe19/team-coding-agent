import sys


def main():
    data = sys.stdin.read().split()
    n, m, q = int(data[0]), int(data[1]), int(data[2])
    pos = 3
    L = []
    R = []
    for _ in range(n):
        L.append(int(data[pos]))
        R.append(int(data[pos + 1]))
        pos += 2
    out = []
    for _ in range(q):
        a, b, c, d = (int(x) for x in data[pos:pos + 4])
        pos += 4
        tot = 0
        for r in range(a - 1, b):
            lo = max(L[r], c)
            hi = min(R[r], d)
            if hi >= lo:
                tot += hi - lo + 1
        out.append(str(tot))
    print("\n".join(out))


main()
