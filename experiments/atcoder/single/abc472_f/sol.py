import sys

def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0]); q = int(data[1])
    xs = [int(data[2 + 2 * i]) for i in range(n)]
    ys = [int(data[3 + 2 * i]) for i in range(n)]
    # edge i: from vertex i to vertex (i+1)%n ; prefix sums over doubled edge list
    c = [0] * n
    mx = [0] * n
    my = [0] * n
    for i in range(n):
        j = (i + 1) % n
        cr = xs[i] * ys[j] - xs[j] * ys[i]
        c[i] = cr
        mx[i] = (xs[i] + xs[j]) * cr
        my[i] = (ys[i] + ys[j]) * cr
    # prefix over doubled array, length 2n+1
    PC = [0] * (2 * n + 1)
    PX = [0] * (2 * n + 1)
    PY = [0] * (2 * n + 1)
    for i in range(2 * n):
        k = i % n
        PC[i + 1] = PC[i] + c[k]
        PX[i + 1] = PX[i] + mx[k]
        PY[i + 1] = PY[i] + my[k]
    out = []
    idx = 2 + 2 * n
    for _ in range(q):
        u = int(data[idx]) - 1; v = int(data[idx + 1]) - 1
        idx += 2
        # chain u -> u+1 -> ... -> v (CCW), edges u..v-1 ; then closing edge v -> u
        s = u
        e = v if v >= u else v + n  # edges index from s to e-1 in doubled array
        area2 = PC[e] - PC[s]
        mxs = PX[e] - PX[s]
        mys = PY[e] - PY[s]
        # closing edge v -> u
        cr = xs[v] * ys[u] - xs[u] * ys[v]
        area2 += cr
        mxs += (xs[v] + xs[u]) * cr
        mys += (ys[v] + ys[u]) * cr
        den = 3 * area2
        out.append("%.15f %.15f" % (mxs / den, mys / den))
    sys.stdout.write("\n".join(out) + "\n")

main()
