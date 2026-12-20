import sys


def main():
    data = sys.stdin.buffer.read().split()
    pos = 0
    T = int(data[pos])
    pos += 1
    out = []
    SHIFT = 1 << 64
    QBIG = 1 << 100
    for _ in range(T):
        n = int(data[pos])
        pos += 1
        pts = []
        for _ in range(n):
            x = int(data[pos])
            y = int(data[pos + 1])
            pos += 2
            pts.append((x, y))

        # exact angular key: quadrant index, then slope of the rotated vector
        keyed = []
        for x, y in pts:
            if x > 0 and y >= 0:
                q, xp, yp = 0, x, y
            elif x <= 0 and y > 0:
                q, xp, yp = 1, y, -x
            elif x < 0 and y <= 0:
                q, xp, yp = 2, -x, -y
            else:  # x >= 0 and y < 0
                q, xp, yp = 3, -y, x
            keyed.append((q * QBIG + (yp * SHIFT) // xp, x, y))
        keyed.sort()
        X = [t[1] for t in keyed]
        Y = [t[2] for t in keyed]
        XX = X + X
        YY = Y + Y

        best = 0
        j = 0
        for i in range(n):
            if j < i + 1:
                j = i + 1
            xi = X[i]
            yi = Y[i]
            # stars strictly counter-clockwise within (0, pi) of star i
            while j < i + n and xi * YY[j] - yi * XX[j] > 0:
                j += 1
            c = j - (i + 1)
            cand = max(c + 1, n - c)
            if cand > best:
                best = cand
        out.append(str(best))
    sys.stdout.write("\n".join(out) + "\n")


main()
