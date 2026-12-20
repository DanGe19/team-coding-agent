import sys

# Half-plane through the origin with boundary avoiding all stars.
# Let n be the normal of the boundary line. Critical normals are +-perp(p_j).
# Stars with dot(n,p) = 0 for such a critical normal are only p_j itself
# (no two stars are collinear with the origin). Tilting the normal slightly
# towards p_j includes p_j, so the best value for a critical normal n is
#   #{i : dot(n, p_i) > 0} + 1,
# and every generic half-plane is dominated by one of these.


def main():
    data = sys.stdin.buffer.read().split()
    t = int(data[0])
    pos = 1
    out = []
    for _ in range(t):
        n = int(data[pos])
        pos += 1
        P = []
        for _ in range(n):
            P.append((int(data[pos]), int(data[pos + 1])))
            pos += 2
        best = 0
        for (x, y) in P:
            for (nx, ny) in ((-y, x), (y, -x)):
                cnt = 0
                for (a, b) in P:
                    if a * nx + b * ny > 0:
                        cnt += 1
                if cnt + 1 > best:
                    best = cnt + 1
        out.append(str(best))
    print('\n'.join(out))


main()
