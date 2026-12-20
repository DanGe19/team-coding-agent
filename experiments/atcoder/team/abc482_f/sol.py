import sys
import numpy as np

INF = 1 << 60


def factorize(n):
    """Trial division by primes up to 1e7 (vectorised with numpy).

    After removing all primes <= 1e7 the remainder m (<= 1e14) is 1 or a prime,
    because a product of two primes > 1e7 exceeds 1e14.
    """
    f = {}
    if n == 1:
        return f
    LIM = 10 ** 7
    sieve = np.ones(LIM + 1, dtype=bool)
    sieve[:2] = False
    for i in range(2, int(LIM ** 0.5) + 1):
        if sieve[i]:
            sieve[i * i::i] = False
    primes = np.nonzero(sieve)[0].astype(np.int64)
    # only primes that actually divide n matter
    divs = primes[(n % primes) == 0]
    m = n
    for p in divs.tolist():
        while m % p == 0:
            f[p] = f.get(p, 0) + 1
            m //= p
    if m > 1:
        f[m] = f.get(m, 0) + 1
    return f


def prime_power_table(p, M):
    """Return (residues, min_exponents) for p^a mod M, a = 0,1,2,...

    Each residue is listed once with its smallest exponent.
    """
    seen = {}
    cur = 1 % M
    a = 0
    res = []
    exps = []
    while cur not in seen:
        seen[cur] = a
        res.append(cur)
        exps.append(a)
        cur = (cur * p) % M
        a += 1
    return np.array(res, dtype=np.int64), np.array(exps, dtype=np.int64)


def combine(g, S, C, M):
    """Min-max product: new[y*s mod M] = min(max(g[y], c)) over y in supp(g), (s,c) in S x C."""
    new = np.full(M, INF, dtype=np.int64)
    ys = np.nonzero(g < INF)[0].astype(np.int64)
    vals = g[ys]
    if ys.size == 0 or S.size == 0:
        return new
    B = max(1, int(2 * 10 ** 7 // max(1, S.size)))
    for st in range(0, ys.size, B):
        yc = ys[st:st + B]
        vc = vals[st:st + B]
        tgt = ((yc[:, None] * S[None, :]) % M).ravel()
        val = np.maximum(vc[:, None], C[None, :]).ravel()
        np.minimum.at(new, tgt, val)
    return new


def main():
    N, M = map(int, sys.stdin.read().split())
    fac = factorize(N)
    g = np.full(M, INF, dtype=np.int64)
    g[1 % M] = 0
    for p, v in fac.items():
        S, E = prime_power_table(p % M if M > 1 else 0, M) if M > 1 else (np.array([0]), np.array([0]))
        # cost of exponent a is ceil(a / v)
        C = (E + v - 1) // v
        g = combine(g, S, C, M)
    out = []
    for k in range(M):
        if g[k] >= INF:
            out.append("-1")
        else:
            out.append(str(max(1, int(g[k]))))
    sys.stdout.write("\n".join(out) + "\n")


main()
