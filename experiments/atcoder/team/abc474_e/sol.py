import sys


def main():
    data = sys.stdin.buffer.read().split()
    t = int(data[0])
    p = 1
    out = []
    for _ in range(t):
        n = int(data[p])
        p += 1
        vals = data[p:p + 2 * n]
        p += 2 * n
        A = [int(x) for x in vals[0::2]]
        B = [int(x) for x in vals[1::2]]
        sumA = sum(A)
        m = min(A)
        d = sorted((a - b for a, b in zip(A, B)), reverse=True)
        best = sumA  # x = 0
        acc = 0
        for x in range(1, n + 1):
            acc += d[x - 1]
            extra = 2 * x - n
            cost = sumA - acc + (m * extra if extra > 0 else 0)
            if cost < best:
                best = cost
        out.append(best)
    sys.stdout.write("\n".join(map(str, out)) + "\n")


main()
