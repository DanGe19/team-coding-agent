import sys


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    q = int(data[1])
    p = 2
    xs = [0] * n
    ys = [0] * n
    for i in range(n):
        xs[i] = int(data[p])
        ys[i] = int(data[p + 1])
        p += 2
    # per-edge terms for edge k: (k -> k+1 mod n)
    er = [0] * n
    ex = [0] * n
    ey = [0] * n
    for k in range(n):
        k1 = k + 1 if k + 1 < n else 0
        cr = xs[k] * ys[k1] - xs[k1] * ys[k]
        er[k] = cr
        ex[k] = (xs[k] + xs[k1]) * cr
        ey[k] = (ys[k] + ys[k1]) * cr
    # prefix sums over doubled edge list
    m = 2 * n
    PR = [0] * (m + 1)
    PX = [0] * (m + 1)
    PY = [0] * (m + 1)
    for t in range(m):
        k = t if t < n else t - n
        PR[t + 1] = PR[t] + er[k]
        PX[t + 1] = PX[t] + ex[k]
        PY[t + 1] = PY[t] + ey[k]
    out = []
    for _ in range(q):
        u = int(data[p]) - 1
        v = int(data[p + 1]) - 1
        p += 2
        i = u
        j = v
        if j < i:
            j += n
        sr = PR[j] - PR[i]
        sx = PX[j] - PX[i]
        sy = PY[j] - PY[i]
        # closing edge v -> u
        cr = xs[v] * ys[u] - xs[u] * ys[v]
        sr += cr
        sx += (xs[v] + xs[u]) * cr
        sy += (ys[v] + ys[u]) * cr
        den = 3 * sr
        out.append("%.15f %.15f" % (sx / den, sy / den))
    sys.stdout.write("\n".join(out) + "\n")


main()
