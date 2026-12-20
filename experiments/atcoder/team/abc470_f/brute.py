import sys

MOD = 998244353


def main():
    data = sys.stdin.read().split()
    N = int(data[0])
    M = int(data[1])
    S = data[2]
    edges = []
    p = 3
    for _ in range(M):
        a = int(data[p]) - 1
        b = int(data[p + 1]) - 1
        p += 2
        edges.append((a, b))

    # R_t = set of strings reachable after exactly t swaps.
    # R_{t+1} is a deterministic function of R_t, so the sequence is eventually periodic.
    # Find the cycle exactly, then index it at T = 10^100.
    seen = {}
    seq = []
    cur = frozenset([S])
    t = 0
    while cur not in seen:
        seen[cur] = t
        seq.append(cur)
        nxt = set()
        for s in cur:
            for a, b in edges:
                l = list(s)
                l[a], l[b] = l[b], l[a]
                nxt.add(''.join(l))
        cur = frozenset(nxt)
        t += 1
    mu = seen[cur]
    lam = t - mu
    T = 10 ** 100
    if T < len(seq):
        idx = T
    else:
        idx = mu + (T - mu) % lam
    print(len(seq[idx]) % MOD)


main()
