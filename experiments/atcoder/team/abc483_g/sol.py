import sys
import numpy as np

MOD = 998244353

# Closed form (derived from the decomposition in plan.md, checked against brute.py):
#   if 2K >= N the answer is 0;
#   otherwise, with D = N - 2K (>= 1) and r(s) = N - 1 - 2K + s,
#     answer = N * D * sum_{s=1..K} C(N-1,K) * C(K,s) * C(N-1-K,K-s)
#                     * (K! (K-s)! r(s)!)^2 * s * C(N-K, K-s)^2     (mod MOD)


def main():
    data = sys.stdin.buffer.read().split()
    T = int(data[0])
    cases = []
    p = 1
    maxn = 2
    for _ in range(T):
        N = int(data[p]); K = int(data[p + 1]); p += 2
        cases.append((N, K))
        if N > maxn:
            maxn = N
    LIM = maxn + 2
    fact = [1] * (LIM + 1)
    for i in range(1, LIM + 1):
        fact[i] = fact[i - 1] * i % MOD
    inv = [1] * (LIM + 1)
    inv[LIM] = pow(fact[LIM], MOD - 2, MOD)
    for i in range(LIM, 0, -1):
        inv[i - 1] = inv[i] * i % MOD
    fact_np = np.array(fact, dtype=np.int64)
    inv_np = np.array(inv, dtype=np.int64)

    def C(n, k):
        if k < 0 or n < 0 or k > n:
            return 0
        return fact[n] * inv[k] % MOD * inv[n - k] % MOD

    out = []
    for N, K in cases:
        if 2 * K >= N:
            out.append(0)
            continue
        D = N - 2 * K
        ck = C(N - 1, K)
        if K <= 64:
            total = 0
            for s in range(1, K + 1):
                r = N - 1 - 2 * K + s
                ks = K - s
                pairs = ck * C(K, s) % MOD * C(N - 1 - K, ks) % MOD
                base = fact[K] * fact[ks] % MOD * fact[r] % MOD
                c = C(N - K, ks)
                term = pairs * base % MOD * base % MOD * s % MOD * c % MOD * c % MOD
                total = (total + term) % MOD
        else:
            s = np.arange(1, K + 1, dtype=np.int64)
            ks = K - s
            r = N - 1 - 2 * K + s
            # C(K, s) * C(N-1-K, ks)
            pairs = (fact[K] * inv_np[s]) % MOD * inv_np[ks] % MOD
            pairs = pairs * (fact[N - 1 - K]) % MOD * inv_np[ks] % MOD * inv_np[r] % MOD
            pairs = pairs * ck % MOD
            base = fact_np[ks] * fact[K] % MOD * fact_np[r] % MOD
            # C(N-K, ks) = (N-K)! / (ks! * r+1 ...) computed as fact[N-K] * inv[ks] * inv[N-K-ks]
            # N-K-ks = N-2K+s = r+1
            c = fact[N - K] * inv_np[ks] % MOD * inv_np[r + 1] % MOD
            term = pairs * base % MOD * base % MOD * s % MOD * c % MOD * c % MOD
            total = int(term.sum() % MOD)
        out.append(N % MOD * D % MOD * total % MOD)
    sys.stdout.write("\n".join(map(str, out)) + "\n")


main()
