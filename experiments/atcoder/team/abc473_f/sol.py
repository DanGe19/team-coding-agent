import sys


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    s = data[1]
    q = int(data[2])
    size = 1
    while size < n:
        size <<= 1
    INF = 1 << 60
    sm = [0] * (2 * size)
    mp = [INF] * (2 * size)
    for i in range(n):
        v = 1 if s[i] == 65 else -1  # 65 == ord('A')
        sm[size + i] = v
        mp[size + i] = v
    for i in range(size - 1, 0, -1):
        a = 2 * i
        sa = sm[a]
        sm[i] = sa + sm[a + 1]
        m2 = sa + mp[a + 1]
        m1 = mp[a]
        mp[i] = m1 if m1 < m2 else m2
    out = []
    p = 3
    for _ in range(q):
        if data[p] == b"1":
            i = int(data[p + 1]) - 1
            v = 1 if data[p + 2] == b"A" else -1
            p += 3
            x = size + i
            sm[x] = v
            mp[x] = v
            x >>= 1
            while x:
                a = 2 * x
                sa = sm[a]
                sm[x] = sa + sm[a + 1]
                m2 = sa + mp[a + 1]
                m1 = mp[a]
                mp[x] = m1 if m1 < m2 else m2
                x >>= 1
        else:
            lo = int(data[p + 1]) - 1 + size
            hi = int(data[p + 2]) + size
            p += 3
            acc = 0
            ok = True
            rights = []
            while lo < hi:
                if lo & 1:
                    if acc + mp[lo] < 0:
                        ok = False
                        break
                    acc += sm[lo]
                    lo += 1
                if hi & 1:
                    hi -= 1
                    rights.append(hi)
                lo >>= 1
                hi >>= 1
            if ok:
                for node in reversed(rights):
                    if acc + mp[node] < 0:
                        ok = False
                        break
                    acc += sm[node]
            out.append("Yes" if ok else "No")
    sys.stdout.write("\n".join(out) + ("\n" if out else ""))


main()
