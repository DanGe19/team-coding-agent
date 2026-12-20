import sys


def best_cost(prods, n):
    # For each product choose a = number of purchases without coupon (0..n),
    # c = 1 if it is bought once with a coupon (more than one coupon purchase
    # of the same product is never useful, so c in {0,1}), requiring a + c >= 1.
    # Ordering: all coupon-free purchases first, so feasibility is
    # sum(c) <= sum(a). DP state D = sum(a) - sum(c), value = min yen.
    INF = float('inf')
    dp = {0: 0}
    for A, B in prods:
        nd = {}
        for D, cost in dp.items():
            for a in range(n + 1):
                for c in (0, 1):
                    if a + c < 1:
                        continue
                    nD = D + a - c
                    nc = cost + a * A + c * B
                    if nc < nd.get(nD, INF):
                        nd[nD] = nc
        dp = nd
    return min(v for D, v in dp.items() if D >= 0)


def main():
    d = sys.stdin.read().split()
    p = 0
    t = int(d[p]); p += 1
    out = []
    for _ in range(t):
        n = int(d[p]); p += 1
        prods = []
        for _ in range(n):
            prods.append((int(d[p]), int(d[p + 1])))
            p += 2
        out.append(str(best_cost(prods, n)))
    print("\n".join(out))


main()
