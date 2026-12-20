import sys
import random
from math import gcd
import numpy as np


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
        x = random.randrange(2, n)
        y = x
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
    for p in (2, 3, 5, 7, 11, 13):
        if n % p == 0:
            while n % p == 0:
                out[p] = out.get(p, 0) + 1
                n //= p
            factor(n, out)
            return
    d = pollard(n)
    factor(d, out)
    factor(n // d, out)


def main():
    data = sys.stdin.read().split()
    N = int(data[0]); M = int(data[1])
    if M == 1:
        print(1)
        return
    fac = {}
    factor(N, fac)
    primes = sorted(fac.items())
    one = 1 % M

    if len(primes) == 1:
        # single prime p with exponent a: residues p^e, cost ceil(e/a)
        p, a = primes[0]
        ans = [-1] * M
        cur = one
        seen = set()
        e = 0
        while cur not in seen:
            seen.add(cur)
            if ans[cur] == -1:
                ans[cur] = max(1, (e + a - 1) // a)
            cur = cur * p % M
            e += 1
        out = [str(v) for v in ans]
        sys.stdout.write('\n'.join(out) + '\n')
        return

    r = len(primes)
    ps = [p for p, _ in primes]
    As = [a for _, a in primes]

    # R_inf: all residues reachable with unbounded exponents (BFS closure from 1)
    reach = np.zeros(M, dtype=bool)
    reach[one] = True
    frontier = np.array([one], dtype=np.int64)
    pm = [p % M for p in ps]
    while frontier.size:
        nxt = []
        for pmj in pm:
            cand = (frontier * pmj) % M
            cand = np.unique(cand)
            cand = cand[~reach[cand]]
            reach[cand] = True
            nxt.append(cand)
        frontier = np.unique(np.concatenate(nxt)) if nxt else np.array([], dtype=np.int64)
    total_reach = int(reach.sum())

    # power tables pw[j][e] = p_j^e mod M, extended on demand
    pw = [[one] for _ in range(r)]
    def ensure(j, upto):
        lst = pw[j]
        while len(lst) <= upto:
            lst.append(lst[-1] * pm[j] % M)

    ans = np.full(M, -1, dtype=np.int64)
    found = np.zeros(M, dtype=bool)
    found[one] = True
    ans[one] = 0
    count = 1
    T = 0
    while count < total_reach:
        T += 1
        for j in range(r):
            ensure(j, T * As[j])
        for i in range(r):
            arr = np.array([1], dtype=np.int64)
            for j in range(r):
                if j < i:
                    hi = (T - 1) * As[j]
                    vals = pw[j][0:hi + 1]
                elif j == i:
                    lo = (T - 1) * As[j] + 1
                    hi = T * As[j]
                    vals = pw[j][lo:hi + 1]
                else:
                    hi = T * As[j]
                    vals = pw[j][0:hi + 1]
                vals_arr = np.array(vals, dtype=np.int64)
                if vals_arr.size == 0:
                    arr = np.array([], dtype=np.int64)
                    break
                arr = (arr[:, None] * vals_arr[None, :]).ravel() % M
            if arr.size == 0:
                continue
            new = np.unique(arr)
            new = new[~found[new]]
            if new.size:
                found[new] = True
                ans[new] = T
                count += int(new.size)
            if count >= total_reach:
                break

    out_vals = []
    res_list = ans.tolist()
    for k in range(M):
        v = res_list[k]
        out_vals.append('-1' if v < 0 else str(max(1, v)))
    sys.stdout.write('\n'.join(out_vals) + '\n')


main()
