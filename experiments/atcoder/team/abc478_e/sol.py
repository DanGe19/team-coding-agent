import sys


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    q = int(data[1])
    EU = [0] * q
    EV = [0] * q
    EW = [0] * q
    adj = [[] for _ in range(n + 1)]
    pos = 2
    for e in range(q):
        t = data[pos]
        u = int(data[pos + 1])
        v = int(data[pos + 2])
        pos += 3
        w = 1 if t == b"1" else 0
        EU[e] = u
        EV[e] = v
        EW[e] = w
        adj[u].append(e)
    # iterative Tarjan SCC; comp ids are assigned in reverse topological order
    index = [-1] * (n + 1)
    low = [0] * (n + 1)
    onst = bytearray(n + 1)
    comp = [-1] * (n + 1)
    it = [0] * (n + 1)
    st = []
    counter = 0
    ncomp = 0
    for s in range(1, n + 1):
        if index[s] != -1:
            continue
        index[s] = low[s] = counter
        counter += 1
        st.append(s)
        onst[s] = 1
        cs = [s]
        while cs:
            v = cs[-1]
            av = adj[v]
            if it[v] < len(av):
                e = av[it[v]]
                it[v] += 1
                w = EV[e]
                if index[w] == -1:
                    index[w] = low[w] = counter
                    counter += 1
                    st.append(w)
                    onst[w] = 1
                    cs.append(w)
                elif onst[w]:
                    if index[w] < low[v]:
                        low[v] = index[w]
            else:
                cs.pop()
                if low[v] == index[v]:
                    while True:
                        w = st.pop()
                        onst[w] = 0
                        comp[w] = ncomp
                        if w == v:
                            break
                    ncomp += 1
                if cs:
                    p = cs[-1]
                    if low[v] < low[p]:
                        low[p] = low[v]
    # a strict constraint inside one SCC is contradictory
    for e in range(q):
        if EW[e] and comp[EU[e]] == comp[EV[e]]:
            sys.stdout.write("No\n")
            return
    members = [[] for _ in range(ncomp)]
    for v in range(1, n + 1):
        members[comp[v]].append(v)
    lvl = [1] * ncomp
    # comps with larger id come earlier in topological order
    for c in range(ncomp - 1, -1, -1):
        lc = lvl[c] 
        for v in members[c]:
            for e in adj[v]:
                cw = comp[EV[e]]
                if cw != c:
                    val = lc + EW[e]
                    if val > lvl[cw]:
                        lvl[cw] = val
    if max(lvl) > n:
        sys.stdout.write("No\n")
        return
    A = [0] * (n + 1)
    for v in range(1, n + 1):
        A[v] = lvl[comp[v]]
    sys.stdout.write("Yes\n" + " ".join(map(str, A[1:])) + "\n")


main()
