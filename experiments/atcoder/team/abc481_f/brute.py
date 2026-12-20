import sys

MOD = 998244353

# Shortest-length walk always has the smallest value, because all digits are
# 1..9 (no zeros), so a walk with more edges is a larger number. Walk lengths
# up to N+1 are tried; for each length k, f_k(v) is the lexicographically
# smallest digit string of a walk of length k from 1 to v (same-length strings
# compare like numbers). The answer for v is the smallest (length, string).


def main():
    d = sys.stdin.read().split()
    n, m = int(d[0]), int(d[1])
    edges = []
    p = 2
    for _ in range(m):
        a, b, c = int(d[p]), int(d[p + 1]), str(int(d[p + 2]))
        p += 3
        edges.append((a, b, c))
    K = n + 1
    f = [None] * (n + 1)
    f[1] = ''
    best = [None] * (n + 1)
    for k in range(1, K + 1):
        g = [None] * (n + 1)
        for a, b, c in edges:
            if f[a] is not None:
                s = f[a] + c
                if g[b] is None or s < g[b]:
                    g[b] = s
        f = g
        for v in range(1, n + 1):
            if f[v] is not None:
                key = (k, f[v])
                if best[v] is None or key < best[v]:
                    best[v] = key
    out = []
    for v in range(2, n + 1):
        out.append(str(int(best[v][1]) % MOD))
    print('\n'.join(out))


main()
