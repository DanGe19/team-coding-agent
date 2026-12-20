import sys

def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0]); m = int(data[1])
    s = data[2].decode()
    MOD = 998244353
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    idx = 3
    for _ in range(m):
        a = int(data[idx]) - 1; b = int(data[idx + 1]) - 1
        idx += 2
        ra = find(a); rb = find(b)
        if ra != rb:
            parent[ra] = rb
    # group vertices into components, only components containing an edge matter
    has_edge = [False] * n
    idx = 3
    for _ in range(m):
        a = int(data[idx]) - 1
        idx += 2
        has_edge[find(a)] = True
    comp_chars = {}
    for v in range(n):
        r = find(v)
        if has_edge[r]:
            comp_chars.setdefault(r, []).append(s[v])
    fact = [1] * (n + 1)
    for i in range(1, n + 1):
        fact[i] = fact[i - 1] * i % MOD
    rich = False
    prod_multi = 1
    prod_fact = 1
    for r, chars in comp_chars.items():
        cnt = {}
        for c in chars:
            cnt[c] = cnt.get(c, 0) + 1
        size = len(chars)
        mult = fact[size]
        for c, k in cnt.items():
            if k >= 2:
                rich = True
            mult = mult * pow(fact[k], MOD - 2, MOD) % MOD
        prod_multi = prod_multi * mult % MOD
        prod_fact = prod_fact * fact[size] % MOD
    if rich:
        ans = prod_multi
    else:
        ans = prod_fact * pow(2, MOD - 2, MOD) % MOD
    print(ans)

main()
