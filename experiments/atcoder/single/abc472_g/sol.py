import sys
from collections import deque

def max_flow(n, edges, s, t):
    # Dinic; edges: list of (u, v, cap)
    graph = [[] for _ in range(n)]
    to = []; cap = []
    def add(u, v, c):
        graph[u].append(len(to)); to.append(v); cap.append(c)
        graph[v].append(len(to)); to.append(u); cap.append(0)
    for u, v, c in edges:
        add(u, v, c)
    flow = 0
    INF = float('inf')
    while True:
        level = [-1] * n
        level[s] = 0
        dq = deque([s])
        while dq:
            u = dq.popleft()
            for e in graph[u]:
                if cap[e] > 0 and level[to[e]] < 0:
                    level[to[e]] = level[u] + 1
                    dq.append(to[e])
        if level[t] < 0:
            break
        it = [0] * n
        def dfs(u, f):
            if u == t:
                return f
            while it[u] < len(graph[u]):
                e = graph[u][it[u]]
                v = to[e]
                if cap[e] > 0 and level[v] == level[u] + 1:
                    d = dfs(v, min(f, cap[e]))
                    if d > 0:
                        cap[e] -= d
                        cap[e ^ 1] += d
                        return d
                it[u] += 1
            return 0
        while True:
            f = dfs(s, INF)
            if f <= 0:
                break
            flow += f
    return flow

def main():
    data = sys.stdin.read().split()
    H = int(data[0]); W = int(data[1])
    grid = data[2:2 + H]
    run_id = [[-1] * W for _ in range(H)]
    weights = []
    for i in range(H):
        j = 0
        while j < W:
            if grid[i][j] == '#':
                j += 1
                continue
            rid = len(weights)
            w = 0
            while j < W and grid[i][j] != '#':
                run_id[i][j] = rid
                c = grid[i][j]
                if c == '+':
                    w += 1
                elif c == '-':
                    w -= 1
                j += 1
            weights.append(w)
    n_runs = len(weights)
    dag = set()
    for i in range(H - 1):
        for j in range(W):
            if run_id[i][j] >= 0 and run_id[i + 1][j] >= 0:
                dag.add((run_id[i][j], run_id[i + 1][j]))
    # max weight closure: keeping b requires keeping every a with edge a->b
    S = n_runs; T = n_runs + 1
    INF = 10 ** 9
    edges = []
    total_pos = 0
    for v, w in enumerate(weights):
        if w > 0:
            edges.append((S, v, w)); total_pos += w
        elif w < 0:
            edges.append((v, T, -w))
    for a, b in dag:
        edges.append((b, a, INF))
    flow = max_flow(n_runs + 2, edges, S, T)
    print(total_pos - flow)

main()
