import sys

def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0]); k = int(data[1])
    a = [int(x) for x in data[2:2 + n]]
    MOD = 998244353
    s1 = 0
    s2 = 0
    for x in a:
        s1 += x
        s2 += x * x
    s1 %= MOD
    s2 %= MOD
    # sum over K-subsets of (sum)^2 = C(n-1,k-1)*S2 + C(n-2,k-2)*(S1^2 - S2)
    fact = [1] * (n + 1)
    for i in range(1, n + 1):
        fact[i] = fact[i - 1] * i % MOD
    inv = [1] * (n + 1)
    inv[n] = pow(fact[n], MOD - 2, MOD)
    for i in range(n, 0, -1):
        inv[i - 1] = inv[i] * i % MOD

    def C(p, q):
        if q < 0 or p < 0 or q > p:
            return 0
        return fact[p] * inv[q] % MOD * inv[p - q] % MOD

    ans = C(n - 1, k - 1) * s2 % MOD
    ans = (ans + C(n - 2, k - 2) * ((s1 * s1 - s2) % MOD)) % MOD
    print(ans)

main()
