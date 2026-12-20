import sys


def main():
    data = sys.stdin.read().split()
    n = int(data[0])
    mod = int(data[1])
    a = [int(x) for x in data[2:2 + n]]
    b = [int(x) for x in data[2 + n:2 + 2 * n]]
    # count of participants per cell (0-indexed)
    cells = []
    for r in range(n):
        for c in range(n):
            k = (a[r] * b[c]) % mod
            if k:
                cells.append((r, c, k))
    ans = 0
    for ti in range(n):
        for tj in range(n):
            f = 0
            for r, c, k in cells:
                f += k * max(abs(r - ti), abs(c - tj))
            ans ^= f + ti * n + tj
    print(ans)


main()
