import sys

MOD = 998244353


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    m = int(data[1])
    head = [[] for _ in range(n)]
    p = 2
    for _ in range(m):
        a = int(data[p]) - 1
        b = int(data[p + 1]) - 1
        c = int(data[p + 2])
        p += 3
        head[a].append((b, c))
    # BFS distances (hop counts) from vertex 1
    dist = [-1] * n
    dist[0] = 0
    layer = [0]
    layers = []
    while layer:
        layers.append(layer)
        nxt = []
        for w in layer:
            dw = dist[w] + 1
            for u, _c in head[w]:
                if dist[u] < 0:
                    dist[u] = dw
                    nxt.append(u)
        layer = nxt
    # Minimal score = minimal length first (digits are 1..9), then lex-min digit
    # string among shortest walks. Every such walk lies in the BFS DAG, so the
    # lex-min string of layer d+1 vertices is built from lex-min strings of layer d.
    rank = [0] * n   # dense order rank of the vertex's lex-min string within its layer
    val = [0] * n    # value of that string modulo MOD
    for d in range(len(layers) - 1):
        cur = layers[d]
        nxtl = layers[d + 1]
        best = {}
        bestw = {}
        for w in cur:
            rw10 = rank[w] * 10
            for u, c in head[w]:
                if dist[u] == d + 1:
                    key = rw10 + c
                    old = best.get(u)
                    if old is None or key < old:
                        best[u] = key
                        bestw[u] = w
        # dense ranks of the distinct keys in this layer
        keyset = sorted(set(best[u] for u in nxtl))
        index = {k: i for i, k in enumerate(keyset)}
        for u in nxtl:
            k = best[u]
            rank[u] = index[k]
            w = bestw[u]
            val[u] = (val[w] * 10 + (k - rank[w] * 10)) % MOD
    # note: rank[w] for w in cur is already final (set when cur was built)
    out = []
    for v in range(1, n):
        out.append(str(val[v]))
    sys.stdout.write('\n'.join(out) + '\n')


main()
