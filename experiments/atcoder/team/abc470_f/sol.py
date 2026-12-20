import sys
from collections import Counter


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    m = int(data[1])
    s = data[2].decode()
    MOD = 998244353
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    p = 3
    for _ in range(m):
        a = int(data[p]) - 1
        b = int(data[p + 1]) - 1
        p += 2
        ra = find(a)
        rb = find(b)
        if ra != rb:
            parent[ra] = rb

    root = [find(i) for i in range(n)]
    size = Counter(root)
    letter_cnt = Counter()
    for i in range(n):
        letter_cnt[root[i] * 26 + (ord(s[i]) - 97)] += 1
    flag = any(c >= 2 for c in letter_cnt.values())

    fact = [1] * (n + 1)
    for i in range(1, n + 1):
        fact[i] = fact[i - 1] * i % MOD
    inv_fact = [1] * (n + 1)
    inv_fact[n] = pow(fact[n], MOD - 2, MOD)
    for i in range(n, 0, -1):
        inv_fact[i - 1] = inv_fact[i] * i % MOD

    ans = 1
    for sz in size.values():
        ans = ans * fact[sz] % MOD
    if flag:
        for c in letter_cnt.values():
            ans = ans * inv_fact[c] % MOD
    else:
        ans = ans * pow(2, MOD - 2, MOD) % MOD
    print(ans)


main()
