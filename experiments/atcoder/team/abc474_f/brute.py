import sys


def main():
    d = sys.stdin.read().split()
    n = int(d[0])
    a = [int(x) for x in d[1:1 + n]]
    lo = max(a)
    best = None
    # Let T be the common final value (T >= max(a)). Let x_i = number of
    # operations on index i. Final value of j: a_j + sum over multiples i of j of x_i = T.
    # Solve from j = n down to 1: x_j is forced. Need all x_j >= 0.
    for T in range(lo, lo + 300):
        x = [0] * (n + 1)
        ok = True
        for j in range(n, 0, -1):
            s = T - a[j - 1] - sum(x[i] for i in range(2 * j, n + 1, j))
            if s < 0:
                ok = False
                break
            x[j] = s
        if ok:
            total = sum(x)
            if best is None or total < best:
                best = total
    print(best if best is not None else -1)


main()
