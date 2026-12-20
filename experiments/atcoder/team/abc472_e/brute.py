import sys

sys.setrecursionlimit(100000)


def find_odd_cycle(N, edges):
    # exhaustive DFS: the cycle's smallest vertex is s, and the rest are > s
    adj = [[] for _ in range(N + 1)]
    for a, b in edges:
        adj[a].append(b)
        adj[b].append(a)
    for s in range(1, N + 1):
        path = [s]
        onp = [False] * (N + 1)
        onp[s] = True
        found = [None]

        def dfs(u):
            for w in adj[u]:
                if w == s:
                    if len(path) >= 3 and len(path) % 2 == 1:
                        found[0] = list(path)
                        return True
                elif w > s and not onp[w]:
                    onp[w] = True
                    path.append(w)
                    if dfs(w):
                        return True
                    path.pop()
                    onp[w] = False
            return False

        if dfs(s):
            return found[0]
    return None


def main():
    d = sys.stdin.read().split()
    p = 0
    T = int(d[p])
    p += 1
    out = []
    for _ in range(T):
        N = int(d[p])
        M = int(d[p + 1])
        p += 2
        edges = []
        for _ in range(M):
            edges.append((int(d[p]), int(d[p + 1])))
            p += 2
        cyc = find_odd_cycle(N, edges)
        if cyc is None:
            out.append("-1")
        else:
            out.append(str(len(cyc)))
            out.append(" ".join(map(str, cyc)))
    print("\n".join(out))


main()
