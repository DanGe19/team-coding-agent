import sys


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    q = int(data[1])
    x = [0] + [int(v) for v in data[2:2 + n]]
    pos = 2 + n
    adj = [[] for _ in range(n + 1)]
    for _ in range(n - 1):
        u = int(data[pos])
        v = int(data[pos + 1])
        pos += 2
        adj[u].append(v)
        adj[v].append(u)
    # iterative DFS from 1: Euler tour of length 2n (entry and exit occurrences)
    parent = [0] * (n + 1)
    depth = [0] * (n + 1)
    E = []
    entry = [0] * (n + 1)
    exitp = [0] * (n + 1)
    it = [0] * (n + 1)
    stack = [1]
    parent[1] = 0
    entry[1] = 0
    E.append(1)
    while stack:
        v = stack[-1]
        if it[v] < len(adj[v]):
            w = adj[v][it[v]]
            it[v] += 1
            if w == parent[v]:
                continue
            parent[w] = v
            depth[w] = depth[v] + 1
            entry[w] = len(E)
            E.append(w)
            stack.append(w)
        else:
            stack.pop()
            exitp[v] = len(E)
            E.append(v)
    # binary lifting for LCA
    LOG = max(1, (n).bit_length())
    up = [parent[:]]
    up[0][1] = 1
    for _ in range(1, LOG):
        prev = up[-1]
        up.append([prev[prev[v]] for v in range(n + 1)])
    queries = []
    qpos = pos
    for qi in range(q):
        s = int(data[qpos])
        t = int(data[qpos + 1])
        a = int(data[qpos + 2])
        b = int(data[qpos + 3])
        qpos += 4
        # lca
        u, v = s, t
        if depth[u] < depth[v]:
            u, v = v, u
        diff = depth[u] - depth[v]
        k = 0
        while diff:
            if diff & 1:
                u = up[k][u]
            diff >>= 1
            k += 1
        if u != v:
            for k in range(LOG - 1, -1, -1):
                if up[k][u] != up[k][v]:
                    u = up[k][u]
                    v = up[k][v]
            l0 = up[0][u]
        else:
            l0 = u
        lca = l0
        # order the two endpoints by entry time
        p1, p2 = s, t
        if entry[p1] > entry[p2]:
            p1, p2 = p2, p1
        if lca == p1:
            l = entry[p1]
            extra = 0
        else:
            l = exitp[p1]
            extra = lca
        r = entry[p2]
        queries.append((l, r, extra, a, b, qi))
    # Mo's ordering on the Euler array
    total = len(E)
    block = max(1, int(total / max(1, q) ** 0.5))
    queries.sort(key=lambda z: (z[0] // block, z[1] if (z[0] // block) % 2 == 0 else -z[1]))
    # frequency structure
    S = 9
    K = 1 << S
    nb = (n >> S) + 2
    cnt = [0] * (n + 2)
    cntF = [0] * (n + 2)
    bsum = [0] * nb
    inset = bytearray(n + 1)
    ans = [0] * q
    cur_l = 0
    cur_r = -1
    for (l, r, extra, a, b, qi) in queries:
        while cur_r < r:
            cur_r += 1
            v = E[cur_r]
            if inset[v]:
                inset[v] = 0
                y = x[v]
                c = cnt[y]
                cnt[y] = c - 1
                cntF[c] -= 1
                bsum[c >> S] -= 1
                cntF[c - 1] += 1
                bsum[(c - 1) >> S] += 1
            else:
                inset[v] = 1
                y = x[v]
                c = cnt[y]
                cnt[y] = c + 1
                cntF[c] -= 1
                bsum[c >> S] -= 1
                cntF[c + 1] += 1
                bsum[(c + 1) >> S] += 1
        while cur_l > l:
            cur_l -= 1
            v = E[cur_l]
            if inset[v]:
                inset[v] = 0
                y = x[v]
                c = cnt[y]
                cnt[y] = c - 1
                cntF[c] -= 1
                bsum[c >> S] -= 1
                cntF[c - 1] += 1
                bsum[(c - 1) >> S] += 1
            else:
                inset[v] = 1
                y = x[v]
                c = cnt[y]
                cnt[y] = c + 1
                cntF[c] -= 1
                bsum[c >> S] -= 1
                cntF[c + 1] += 1
                bsum[(c + 1) >> S] += 1
        while cur_r > r:
            v = E[cur_r]
            cur_r -= 1
            if inset[v]:
                inset[v] = 0
                y = x[v]
                c = cnt[y]
                cnt[y] = c - 1
                cntF[c] -= 1
                bsum[c >> S] -= 1
                cntF[c - 1] += 1
                bsum[(c - 1) >> S] += 1
            else:
                inset[v] = 1
                y = x[v]
                c = cnt[y]
                cnt[y] = c + 1
                cntF[c] -= 1
                bsum[c >> S] -= 1
                cntF[c + 1] += 1
                bsum[(c + 1) >> S] += 1
        while cur_l < l:
            v = E[cur_l]
            cur_l += 1
            if inset[v]:
                inset[v] = 0
                y = x[v]
                c = cnt[y]
                cnt[y] = c - 1
                cntF[c] -= 1
                bsum[c >> S] -= 1
                cntF[c - 1] += 1
                bsum[(c - 1) >> S] += 1
            else:
                inset[v] = 1
                y = x[v]
                c = cnt[y]
                cnt[y] = c + 1
                cntF[c] -= 1
                bsum[c >> S] -= 1
                cntF[c + 1] += 1
                bsum[(c + 1) >> S] += 1
        if extra:
            # temporarily add the lca vertex
            y = x[extra]
            c = cnt[y]
            cnt[y] = c + 1
            cntF[c] -= 1
            bsum[c >> S] -= 1
            cntF[c + 1] += 1
            bsum[(c + 1) >> S] += 1
        lo = a
        hi = b if b <= n else n
        if lo > hi:
            res = 0
        else:
            bl = lo >> S
            bh = hi >> S
            if bl == bh:
                res = sum(cntF[lo:hi + 1])
            else:
                res = sum(cntF[lo:(bl + 1) << S]) + sum(bsum[bl + 1:bh]) + sum(cntF[bh << S:hi + 1])
        ans[qi] = res
        if extra:
            y = x[extra]
            c = cnt[y]
            cnt[y] = c - 1
            cntF[c] -= 1
            bsum[c >> S] -= 1
            cntF[c - 1] += 1
            bsum[(c - 1) >> S] += 1
    sys.stdout.write("\n".join(map(str, ans)) + "\n")


main()
