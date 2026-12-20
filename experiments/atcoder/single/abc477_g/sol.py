import sys


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    q = int(data[1])
    col = [0] * (n + 1)
    for i in range(1, n + 1):
        col[i] = int(data[1 + i])
    idx = 2 + n
    adj = [[] for _ in range(n + 1)]
    for _ in range(n - 1):
        u = int(data[idx]); v = int(data[idx + 1]); idx += 2
        adj[u].append(v)
        adj[v].append(u)

    # iterative DFS from root 1: tin/tout, depth, parent
    par = [0] * (n + 1)
    depth = [0] * (n + 1)
    tin = [0] * (n + 1)
    tout = [0] * (n + 1)
    seq = [0] * (2 * n)   # marker sequence: enter marker and exit marker per vertex
    timer = 0
    stack = [(1, 0, 0)]
    par[1] = 0
    visited = [False] * (n + 1)
    visited[1] = True
    it = [0] * (n + 1)
    st = [1]
    tin[1] = timer; seq[timer] = 1; timer += 1
    while st:
        v = st[-1]
        if it[v] < len(adj[v]):
            w = adj[v][it[v]]
            it[v] += 1
            if not visited[w]:
                visited[w] = True
                par[w] = v
                depth[w] = depth[v] + 1
                tin[w] = timer; seq[timer] = w; timer += 1
                st.append(w)
        else:
            st.pop()
            tout[v] = timer
            seq[timer] = v; timer += 1

    # binary lifting for LCA
    LOG = max(1, (n).bit_length())
    up = [par]
    up[0][1] = 1
    for k in range(1, LOG):
        prev = up[-1]
        cur = [0] * (n + 1)
        for v in range(1, n + 1):
            cur[v] = prev[prev[v]]
        up.append(cur)

    def lca(a, b):
        if depth[a] < depth[b]:
            a, b = b, a
        diff = depth[a] - depth[b]
        k = 0
        while diff:
            if diff & 1:
                a = up[k][a]
            diff >>= 1
            k += 1
        if a == b:
            return a
        for k in range(LOG - 1, -1, -1):
            if up[k][a] != up[k][b]:
                a = up[k][a]
                b = up[k][b]
        return up[0][a]

    queries = []
    for qi in range(q):
        s = int(data[idx]); t = int(data[idx + 1]); a = int(data[idx + 2]); b = int(data[idx + 3]); idx += 4
        l = lca(s, t)
        if l == s:
            L = tin[s]; R = tin[t]; extra = 0
        else:
            if tin[s] > tin[t]:
                s, t = t, s
            if tin[s] <= tin[t] and l == s:
                L = tin[s]; R = tin[t]; extra = 0
            else:
                L = tout[s]; R = tin[t]; extra = l
        if L > R:
            L, R = R, L
        queries.append((L, R, extra, a, b, qi))

    # Mo's ordering
    import math
    bs = max(1, int((2 * n) / math.sqrt(max(1, q))))
    queries.sort(key=lambda x: (x[0] // bs, x[1] if (x[0] // bs) % 2 == 0 else -x[1]))

    maxc = n + 1
    cnt = [0] * (maxc)           # count of color on current path set
    ncnt = [0] * (n + 2)         # ncnt[k] = number of colors with count k
    inset = [False] * (n + 1)
    SB = 512
    blk = [0] * ((n + 2) // SB + 2)

    # toggle vertex x in/out of set
    def toggle(x):
        c = col[x]
        if inset[x]:
            inset[x] = False
            k = cnt[c]
            ncnt[k] -= 1; blk[k // SB] -= 1
            cnt[c] = k - 1
            if k - 1 >= 1:
                ncnt[k - 1] += 1; blk[(k - 1) // SB] += 1
        else:
            inset[x] = True
            k = cnt[c]
            if k >= 1:
                ncnt[k] -= 1; blk[k // SB] -= 1
            cnt[c] = k + 1
            ncnt[k + 1] += 1; blk[(k + 1) // SB] += 1

    def range_sum(a, b):
        # sum of ncnt[k] for k in [a,b]
        if a > b:
            return 0
        s = 0
        ba = a // SB
        bb = b // SB
        if ba == bb:
            for k in range(a, b + 1):
                s += ncnt[k]
            return s
        for k in range(a, (ba + 1) * SB):
            s += ncnt[k]
        for j in range(ba + 1, bb):
            s += blk[j]
        for k in range(bb * SB, b + 1):
            s += ncnt[k]
        return s

    cur_L = 0
    cur_R = -1
    res = [0] * q
    for (L, R, extra, a, b, qi) in queries:
        while cur_R < R:
            cur_R += 1
            toggle(seq[cur_R])
        while cur_L > L:
            cur_L -= 1
            toggle(seq[cur_L])
        while cur_R > R:
            toggle(seq[cur_R])
            cur_R -= 1
        while cur_L < L:
            toggle(seq[cur_L])
            cur_L += 1
        if extra:
            toggle(extra)
        bb = min(b, n)
        res[qi] = range_sum(a, bb)
        if extra:
            toggle(extra)

    sys.stdout.write("\n".join(map(str, res)) + "\n")


main()
