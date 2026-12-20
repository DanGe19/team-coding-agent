import sys


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    m = int(data[1])
    q = int(data[2])
    Ls = [0] * (n + 1)
    Rs = [0] * (n + 1)
    idx = 3
    for i in range(1, n + 1):
        Ls[i] = int(data[idx]); Rs[i] = int(data[idx + 1]); idx += 2

    # G(x) over rows [A,B] = number of black cells with column <= x.
    # Row i contributes g_i(x) = clamp(x - L_i + 1, 0, len_i).
    # Maintain BIT1 (count of active rows) and BIT0 (constant part):
    #   value_sum = x * S1 + S0 over the row range.
    # activation at x = L_i : S1 += 1, S0 += -(L_i - 1)
    # finish at x = R_i + 1 : S1 -= 1, S0 += R_i
    bit1 = [0] * (n + 1)
    bit0 = [0] * (n + 1)

    def add2(i, v1, v0):
        while i <= n:
            bit1[i] += v1
            bit0[i] += v0
            i += i & (-i)

    def pref(bit, i):
        s = 0
        while i > 0:
            s += bit[i]
            i -= i & (-i)
        return s

    act = [[] for _ in range(m + 2)]
    fin = [[] for _ in range(m + 2)]
    for i in range(1, n + 1):
        act[Ls[i]].append(i)
        fin[Rs[i] + 1].append(i)

    # evaluation points: (x, query index, sign, A, B)
    qA = [0] * q
    qB = [0] * q
    qC = [0] * q
    qD = [0] * q
    evs = [[] for _ in range(m + 2)]
    for k in range(q):
        a = int(data[idx]); b = int(data[idx + 1]); c = int(data[idx + 2]); d = int(data[idx + 3])
        idx += 4
        qA[k] = a; qB[k] = b; qC[k] = c; qD[k] = d
        evs[d].append((k, 1))
        if c - 1 >= 1:
            evs[c - 1].append((k, -1))

    res = [0] * q
    for x in range(1, m + 1):
        for i in act[x]:
            add2(i, 1, -(Ls[i] - 1))
        for i in fin[x]:
            add2(i, -1, Rs[i])
        for k, sg in evs[x]:
            a = qA[k]; b = qB[k]
            s1 = 0; s0 = 0
            i = b
            while i > 0:
                s1 += bit1[i]; s0 += bit0[i]
                i &= i - 1
            i = a - 1
            while i > 0:
                s1 -= bit1[i]; s0 -= bit0[i]
                i &= i - 1
            res[k] += sg * (x * s1 + s0)

    sys.stdout.write("\n".join(map(str, res)) + "\n")


main()
