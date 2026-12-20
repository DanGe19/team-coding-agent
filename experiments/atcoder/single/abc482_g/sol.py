import sys
import networkx as nx


def solve_case(N, M, A, edges):
    # Max simple b-matching via Tutte-style gadget:
    #  - each vertex v gets A[v] copy-nodes
    #  - each edge e=(u,v) gets two nodes eu, ev with edge eu-ev,
    #    eu adjacent to all copies of u, ev adjacent to all copies of v.
    # Max matching size = |E| + (max number of used edges).
    G = nx.Graph()
    copies = []
    cid = 0
    for v in range(N):
        lst = []
        for _ in range(A[v]):
            lst.append(cid)
            cid += 1
        copies.append(lst)
    nxt = cid
    for (u, v) in edges:
        eu = nxt; ev = nxt + 1
        nxt += 2
        G.add_edge(eu, ev)
        for c in copies[u]:
            G.add_edge(eu, c)
        for c in copies[v]:
            G.add_edge(ev, c)
    if G.number_of_edges() == 0:
        return 0
    matching = nx.max_weight_matching(G, maxcardinality=True)
    return len(matching) - len(edges)


def main():
    data = sys.stdin.read().split()
    p = 0
    T = int(data[p]); p += 1
    out = []
    for _ in range(T):
        N = int(data[p]); M = int(data[p + 1]); p += 2
        A = [int(x) for x in data[p:p + N]]; p += N
        edges = []
        for _ in range(M):
            u = int(data[p]) - 1; v = int(data[p + 1]) - 1; p += 2
            edges.append((u, v))
        out.append(str(solve_case(N, M, A, edges)))
    print('\n'.join(out))


main()
