import sys
import numpy as np


def mobius(n):
    # mu[0..n] via linear sieve
    mu = np.zeros(n + 1, dtype=np.int64)
    if n >= 1:
        mu[1] = 1
    is_comp = bytearray(n + 1)
    primes = []
    mu_l = [0] * (n + 1)
    if n >= 1:
        mu_l[1] = 1
    for i in range(2, n + 1):
        if not is_comp[i]:
            primes.append(i)
            mu_l[i] = -1
        for p in primes:
            ip = i * p
            if ip > n:
                break
            is_comp[ip] = 1
            if i % p == 0:
                mu_l[ip] = 0
                break
            mu_l[ip] = -mu_l[i]
    return np.array(mu_l, dtype=np.int64)


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    A = np.array(data[1:1 + n], dtype=np.int64)  # A[j-1] = A_j
    mu = mobius(n)
    Mert = np.cumsum(mu)  # Mert[x] = sum_{m<=x} mu(m)
    # S_j = sum_{m: j*m<=n} mu(m) * A_{j*m}, computed by looping over m
    S = np.zeros(n + 1, dtype=np.int64)  # index j, 1..n
    for m in range(1, n + 1):
        mm = mu[m]
        if mm == 0:
            continue
        cnt = n // m  # j = 1..cnt
        # A_{j*m} for j=1..cnt is A[m-1::m][:cnt]
        vals = A[m - 1::m][:cnt]
        if mm == 1:
            S[1:cnt + 1] += vals
        else:
            S[1:cnt + 1] -= vals
    js = np.arange(1, n + 1, dtype=np.int64)
    Mj = Mert[n // js]  # M(floor(n/j))
    Sj = S[1:n + 1]
    maxA = int(A.max())
    # zero coefficient: need Sj <= 0
    zero = Mj == 0
    if np.any(zero & (Sj > 0)):
        print(-1)
        return
    pos = Mj > 0
    neg = Mj < 0
    L = maxA
    if np.any(pos):
        lo = -((-Sj[pos]) // Mj[pos])  # ceil(S / M), M > 0
        L = max(L, int(lo.max()))
    U = None
    if np.any(neg):
        hi = Sj[neg] // Mj[neg]  # floor(S / M), M < 0 => T <= S/M
        U = int(hi.min())
    if U is not None and L > U:
        print(-1)
        return
    print(L - int(A[0]))


main()
