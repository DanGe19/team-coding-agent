import sys


def main():
    data = sys.stdin.buffer.read().split()
    T = int(data[0])
    pos = 1
    out = []
    S = 1 << 62  # exact angular key: distinct slopes differ by >= 1e-18 > 1/S
    BIG_NEG = -(1 << 200)
    for _ in range(T):
        n = int(data[pos])
        pos += 1
        xs = [0] * n
        ys = [0] * n
        for i in range(n):
            xs[i] = int(data[pos])
            ys[i] = int(data[pos + 1])
            pos += 2
        if n == 1:
            out.append('1')
            continue
        keys = [None] * n
        for i in range(n):
            x = xs[i]
            y = ys[i]
            if y > 0 or (y == 0 and x > 0):
                half = 0
                hx, hy = x, y
            else:
                half = 1
                hx, hy = -x, -y
            if hy == 0:
                sub = BIG_NEG
            else:
                sub = ((-hx) * S) // hy  # increases with polar angle within a half
            keys[i] = (half, sub, i)
        keys.sort()
        order = [k[2] for k in keys]
        px = [xs[i] for i in order]
        py = [ys[i] for i in order]
        best = 0
        r = 0
        for i in range(n):
            if r < i:
                r = i
            xi = px[i]
            yi = py[i]
            lim = i + n
            while r + 1 < lim:
                j = (r + 1) % n
                if xi * py[j] - yi * px[j] > 0:
                    r += 1
                else:
                    break
            c = r - i
            v = c if c > n - c else n - c
            if v > best:
                best = v
        out.append(str(best))
    sys.stdout.write('\n'.join(out) + '\n')


main()
