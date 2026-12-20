import sys
from bisect import bisect_left, insort


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    m = int(data[1])
    k = int(data[2])
    T = data[3]
    tr = T.translate(bytes.maketrans(b"ox", b"10"))
    tint = int(tr, 2)
    mask = (1 << k) - 1
    vals = [0] * n
    p = 4
    for i in range(n):
        s = data[p + i].translate(bytes.maketrans(b"ox", b"10"))
        # bit for question j (1-based) sits at position k - j; rel bit = 1 iff answer equals T
        vals[i] = ~(int(s, 2) ^ tint) & mask
    p += n
    srt = sorted(vals)
    q = int(data[p])
    p += 1
    out = []
    for _ in range(q):
        i = int(data[p]) - 1
        j = int(data[p + 1])
        p += 2
        old = vals[i]
        new = old ^ (1 << (k - j))
        pos = bisect_left(srt, old)
        del srt[pos]
        insort(srt, new)
        vals[i] = new
        # threshold: (M+1)-th largest value if N > M, otherwise 0
        thr = srt[n - m - 1] if n > m else 0
        out.append("Yes" if new > thr else "No")
    sys.stdout.write("\n".join(out) + "\n")


main()
