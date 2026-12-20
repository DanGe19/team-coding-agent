import sys


def factorize(n):
    f = {}
    d = 2
    while d * d <= n:
        while n % d == 0:
            f[d] = f.get(d, 0) + 1
            n //= d
        d += 1 if d == 2 else 2
    if n > 1:
        f[n] = f.get(n, 0) + 1
    return f


def main():
    N, M = map(int, sys.stdin.read().split())
    fac = factorize(N)
    # Any divisor of N^t can be reduced (exponents mod the period of p^a mod M)
    # to exponents <= M+19, so t <= M+19 suffices; use M+30 for safety.
    TCAP = M + 30
    best = [-1] * M
    for t in range(1, TCAP + 1):
        # set of residues mod M of all positive divisors of N^t
        S = {1 % M}
        for p, e in fac.items():
            pw = [pow(p, a, M) for a in range(e * t + 1)]
            S = {(s * w) % M for s in S for w in pw}
        for r in S:
            if best[r] == -1:
                best[r] = t
    print("\n".join(map(str, best)))


main()
