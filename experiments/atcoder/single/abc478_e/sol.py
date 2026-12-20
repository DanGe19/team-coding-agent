import sys


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    q = int(data[1])
    adj = [[] for _ in range(n + 1)]
    strict_edges = []
    idx = 2
    for _ in range(q):
        t = int(data[idx]); u = int(data[idx + 1]); v = int(data[idx + 2]); idx += 3
        # constraint A_u <= A_v (t=0) or A_u < A_v (t=1): edge u -> v
        adj[u].append(v)
        if t == 1:
            strict_edges.append((u, v))

    # iterative Tarjan SCC
    index_of = [-1] * (n + 1)
    low = [0] * (n + 1)
    on_stack = [False] * (n + 1)
    comp = [-1] * (n + 1)
    stack = []
    counter = 0
    ncomp = 0
    for s in range(1, n + 1):
        if index_of[s] != -1:
            continue
        work = [(s, 0)]
        index_of[s] = low[s] = counter; counter += 1
        stack.append(s); on_stack[s] = True
        while work:
            v, pi = work[-1]
            if pi < len(adj[v]):
                work[-1] = (v, pi + 1)
                w = adj[v][pi]
                if index_of[w] == -1:
                    index_of[w] = low[w] = counter; counter += 1
                    stack.append(w); on_stack[w] = True
                    work.append((w, 0))
                elif on_stack[w]:
                    if index_of[w] < low[v]:
                        low[v] = index_of[w]
            else:
                work.pop()
                if work:
                    p = work[-1][0]
                    if low[v] < low[p]:
                        low[p] = low[v]
                if low[v] == index_of[v]:
                    while True:
                        w = stack.pop()
                        on_stack[w] = False
                        comp[w] = ncomp
                        if w == v:
                            break
                    ncomp += 1

    for u, v in strict_edges:
        if comp[u] == comp[v]:
            sys.stdout.write("No\n")
            return

    # Tarjan numbers components in reverse topological order: for an edge u->v
    # across components, comp[u] > comp[v]. So A = ncomp - comp is valid.
    A = [ncomp - comp[i] for i in range(1, n + 1)]
    sys.stdout.write("Yes\n" + " ".join(map(str, A)) + "\n")


main()
