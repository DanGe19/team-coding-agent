import sys

def main():
    data = sys.stdin.buffer.read().split()
    pos = 0
    t = int(data[pos]); pos += 1
    out = []
    for _ in range(t):
        n = int(data[pos]); pos += 1
        ds = []
        sumb = 0
        mina = None
        for _ in range(n):
            a = int(data[pos]); b = int(data[pos + 1]); pos += 2
            ds.append(a - b)
            sumb += b
            if mina is None or a < mina:
                mina = a
        ds.sort()
        best = None
        pref = 0
        for m in range(1, n + 1):
            pref += ds[m - 1]
            extra = n - 2 * m
            if extra < 0:
                extra = 0
            cost = pref + extra * mina
            if best is None or cost < best:
                best = cost
        out.append(sumb + best)
    sys.stdout.write("\n".join(map(str, out)) + "\n")

main()
