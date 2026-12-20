import sys

MOD = 998244353


def solve(N, K):
    # Derived block-table formula (verified against brute force for N<=6):
    # answer = N * (N-1)! * sum over p,s and valid 3x3 tables of
    #          prod(row!) * prod(col!) / prod(cell!)
    # with rows L(K), M(p), H(h) and cols L'(K), M'(s), H'(g).
    # Constraints: u+v <= p and u+z >= s+1.
    m = N - K - 1
    fac = [1] * (N + 2)
    for i in range(1, N + 2):
        fac[i] = fac[i - 1] * i % MOD
    inv = [1] * (N + 2)
    inv[N + 1] = pow(fac[N + 1], MOD - 2, MOD)
    for i in range(N + 1, 0, -1):
        inv[i - 1] = inv[i] * i % MOD
    total = 0
    for p in range(0, m + 1):
        h = m - p
        for s in range(0, m + 1):
            g = m - s
            base = fac[K] * fac[K] % MOD * fac[p] % MOD * fac[h] % MOD * fac[s] % MOD * fac[g] % MOD
            for u in range(0, K + 1):
                for v in range(0, p + 1):
                    if u + v > p:
                        continue
                    r3 = K - u - v
                    if r3 < 0 or r3 > h:
                        continue
                    for z in range(0, min(s, K - u) + 1):
                        if u + z < s + 1:
                            continue
                        c3 = K - u - z
                        if c3 < 0 or c3 > g:
                            continue
                        for n22 in range(0, min(p - v, s - z) + 1):
                            n23 = p - v - n22
                            n32 = s - z - n22
                            n33 = h - r3 - n32
                            if n23 < 0 or n32 < 0 or n33 < 0:
                                continue
                            if c3 + n23 + n33 != g:
                                continue
                            den_inv = (inv[u] * inv[z] % MOD * inv[K - u - z] % MOD
                                       * inv[v] % MOD * inv[n22] % MOD * inv[n23] % MOD
                                       * inv[r3] % MOD * inv[n32] % MOD * inv[n33] % MOD)
                            total = (total + base * den_inv) % MOD
    return N % MOD * fac[N - 1] % MOD * total % MOD


def main():
    data = sys.stdin.read().split()
    T = int(data[0])
    out = []
    for t in range(T):
        N = int(data[1 + 2 * t]); K = int(data[2 + 2 * t])
        out.append(str(solve(N, K)))
    print('\n'.join(out))


main()
