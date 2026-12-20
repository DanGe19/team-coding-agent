import sys
import random
from math import gcd

import numpy as np

SMALL_PRIMES = [p for p in range(2, 1000) if all(p % q for q in range(2, int(p ** 0.5) + 1))]
PRIMES = [p for p in range(2, 200) if all(p % q for q in range(2, int(p ** 0.5) + 1))]


def is_prime(n):
    if n < 2:
        return False
    for p in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
        if n % p == 0:
            return n == p
    d = n - 1
    s = 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for a in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
        x = pow(a, d, n)
        if x == 1 or x == n - 1:
            continue
        for _ in range(s - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True


def pollard(n):
    if n % 2 == 0:
        return 2
    while True:
        c = random.randrange(1, n)
        x = y = random.randrange(2, n)
        d = 1
        while d == 1:
            x = (x * x + c) % n
            y = (y * y + c) % n
            y = (y * y + c) % n
            d = gcd(abs(x - y), n)
        if d != n:
            return d


def factor(n, out):
    if n == 1:
        return
    if is_prime(n):
        out[n] = out.get(n, 0) + 1
        return
    d = pollard(n)
    factor(d, out)
    factor(n // d, out)


def prime_factorization(D):
    res = {}
    for p in SMALL_PRIMES:
        if p * p > D:
            break
        while D % p == 0:
            res[p] = res.get(p, 0) + 1
            D //= p
    if D > 1:
        factor(D, res)
    return res


def hr_candidates(plist, N):
    """Enumerate all y <= N whose exponents over plist are non-increasing.
    Returns (values sorted ascending, prefix-best divisor count, prefix-best value)."""
    BIG = 100
    fv = np.array([1], dtype=np.int64)   # frontier values
    fd = np.array([1], dtype=np.int64)   # frontier divisor counts
    fm = np.array([BIG], dtype=np.int64)  # max exponent allowed for next prime
    all_v = [fv]
    all_d = [fd]
    for p in plist:
        nv, nd, nm = [], [], []
        pe = 1
        e = 0
        while True:
            e += 1
            if pe > N // p:
                break
            pe *= p
            lim = N // pe
            mask = (fm >= e) & (fv <= lim)
            if not mask.any():
                # no frontier element can take exponent e; larger e may still fail too
                # (values only grow), so stop
                break
            nv.append(fv[mask] * pe)
            nd.append(fd[mask] * (e + 1))
            nm.append(np.full(int(mask.sum()), e, dtype=np.int64))
        if not nv:
            break
        fv = np.concatenate(nv)
        fd = np.concatenate(nd)
        fm = np.concatenate(nm)
        all_v.append(fv)
        all_d.append(fd)
    vals = np.concatenate(all_v)
    ds = np.concatenate(all_d)
    order = np.argsort(vals, kind='stable')
    sv = vals[order]
    sd = ds[order]
    cum = np.maximum.accumulate(sd)
    idx = np.arange(len(sv))
    last_rec = np.maximum.accumulate(np.where(sd == cum, idx, 0))
    return sv, cum, sv[last_rec]


def solve(N, D):
    fac = prime_factorization(D)
    best_cnt = -1
    best_x = -1
    for p, a in fac.items():
        c = a - 1
        plist = []
        for q in PRIMES:
            if q != p:
                plist.append(q)
            if len(plist) >= 40:
                break
        sv, cum, bvals = hr_candidates(plist, N)
        pe = 1
        for e in range(0, c + 1):
            if pe > N:
                break
            lim = N // pe
            k = int(np.searchsorted(sv, lim, side='right')) - 1
            cnt = (e + 1) * int(cum[k])
            if cnt > best_cnt:
                best_cnt = cnt
                best_x = pe * int(bvals[k])
            pe *= p
    return best_x


def main():
    data = sys.stdin.read().split()
    t = int(data[0])
    out = []
    p = 1
    for _ in range(t):
        n = int(data[p])
        d = int(data[p + 1])
        p += 2
        out.append(str(solve(n, d)))
    sys.stdout.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
