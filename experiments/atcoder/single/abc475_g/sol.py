import sys
import random
from bisect import bisect_right
from math import gcd

LIMIT = 10**18
BASE_PRIMES = [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59]
_tables = {}


def is_prime(n):
    if n < 2:
        return False
    small = [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37]
    for p in small:
        if n % p == 0:
            return n == p
    d = n - 1
    s = 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for a in small:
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
        f = lambda x: (x * x + c) % n
        x = y = random.randrange(2, n)
        d = 1
        while d == 1:
            x = f(x)
            y = f(f(y))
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


def build_table(primes_excl):
    # candidates m <= LIMIT with nonincreasing exponents over primes_excl
    items = []
    st = [(0, 1, 1, 64)]
    while st:
        i, n, d, mx = st.pop()
        items.append((n, d, n))
        if i >= len(primes_excl):
            continue
        p = primes_excl[i]
        cur = n
        for e in range(1, mx + 1):
            cur *= p
            if cur > LIMIT:
                break
            st.append((i + 1, cur, d * (e + 1), e))
    items.sort()
    ns = [it[0] for it in items]
    best_d = []
    best_m = []
    bd = -1
    bm = 0
    for n, d, _ in items:
        if d > bd:
            bd = d
            bm = n
        best_d.append(bd)
        best_m.append(bm)
    return ns, best_d, best_m


def get_table(p):
    key = p if p in BASE_PRIMES else 0
    if key in _tables:
        return _tables[key]
    primes = [q for q in BASE_PRIMES if q != p]
    t = build_table(primes)
    _tables[key] = t
    return t


def query(p, M):
    ns, best_d, best_m = get_table(p)
    idx = bisect_right(ns, M) - 1
    return best_d[idx], best_m[idx]


def solve(N, D):
    fac = {}
    factor(D, fac)
    best_val = -1
    best_n = None
    for p, e in fac.items():
        pw = 1
        for x in range(e):
            if pw > N:
                break
            M = N // pw
            d, m = query(p, M)
            val = (x + 1) * d
            if val > best_val:
                best_val = val
                best_n = pw * m
            pw *= p
    return best_n


def main():
    data = sys.stdin.read().split()
    t = int(data[0])
    out = []
    pos = 1
    for _ in range(t):
        N = int(data[pos]); D = int(data[pos + 1]); pos += 2
        out.append(str(solve(N, D)))
    sys.stdout.write("\n".join(out) + "\n")


main()
