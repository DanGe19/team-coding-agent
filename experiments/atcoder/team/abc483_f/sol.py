import sys
import numpy as np

KEYMUL = 500001  # > any B
CHUNK_EVENTS = 1 << 22


def main():
    data = sys.stdin.buffer.read().split()
    n = int(data[0])
    vals = np.array(list(map(int, data[1:1 + 2 * n])), dtype=np.int64)
    A = vals[0::2].copy()
    B = vals[1::2].copy()
    q = int(data[1 + 2 * n])
    xs = np.array(list(map(int, data[2 + 2 * n:2 + 2 * n + q])), dtype=np.int64)
    X = int(xs.max()) if q > 0 else 0
    L = X + 1  # domain x = 0..X

    # first hit t0 >= 1 for each term: x ≡ -A (mod B), with t0 = B when the residue is 0
    r = (-A) % B
    t0 = np.where(r == 0, B, r)

    # unique (B, t0) pairs per modulus
    ukey = np.unique(B * KEYMUL + t0)
    ub_of = ukey // KEYMUL
    bvals, ucounts = np.unique(ub_of, return_counts=True)
    # table method costs about L per modulus; event method costs about
    # (#distinct residues) * (X / b) strided writes plus overhead
    cost_event = ucounts * (4 * (X // bvals + 1) + 1500)
    is_table_b = L < cost_event
    table_set = bvals[is_table_b]

    # sort terms by B
    order = np.argsort(B, kind="stable")
    As = A[order]
    Bs = B[order]
    ub, starts = np.unique(Bs, return_index=True)
    ends = np.append(starts[1:], n)

    P = np.zeros(L, dtype=np.int64)
    tb_mask = np.isin(ub, table_set)
    # table part: exact periodic table H_b(y) = sum_i ((y + A_i) mod b)
    for b, s, e in zip(ub[tb_mask].tolist(), starts[tb_mask].tolist(), ends[tb_mask].tolist()):
        a = As[s:e]
        c = np.bincount(a, minlength=b).astype(np.int64)
        T1 = e - s
        T2 = int(a.sum())
        G = np.zeros(b + 1, dtype=np.int64)
        G[:b] = np.cumsum(c[::-1])[::-1]  # G[j] = #{a >= j}
        ar = np.arange(b, dtype=np.int64)
        H = ar * T1 + T2 - b * G[b - ar]
        P += np.resize(H, L)

    # event part: difference method over x.
    # f_E(0) = sum A_i ; f_E(x) = f_E(x-1) + N_E - sub(x) (x >= 1),
    # sub(x) = sum of B_i over event-type i with B_i | (x + A_i).
    ev = ~np.isin(B, table_set)
    Ae = A[ev]
    Be = B[ev]
    NE = int(Ae.size)
    if NE > 0:
        L0 = int(Ae.sum())
        t0e = t0[ev]
        keep = t0e <= X
        t0k = t0e[keep]
        Bk = Be[keep]
        K = (X - t0k) // Bk + 1
        sub = np.zeros(L + 1, dtype=np.float64)
        cs = np.cumsum(K)
        m = t0k.size
        i0 = 0
        while i0 < m:
            base = int(cs[i0 - 1]) if i0 > 0 else 0
            i1 = int(np.searchsorted(cs, base + CHUNK_EVENTS, side="right"))
            if i1 <= i0:
                i1 = i0 + 1
            kk = K[i0:i1]
            tot = int(kk.sum())
            idx = np.repeat(np.arange(i0, i1), kk)
            offs = np.arange(tot, dtype=np.int64) - np.repeat(np.cumsum(kk) - kk, kk)
            pos = t0k[idx] + Bk[idx] * offs
            sub += np.bincount(pos, weights=Bk[idx].astype(np.float64), minlength=L + 1)[: L + 1]
            i0 = i1
        subi = np.rint(sub[1:L]).astype(np.int64)
        Lvals = np.empty(L, dtype=np.int64)
        Lvals[0] = L0
        Lvals[1:] = L0 + np.cumsum(NE - subi)
        P += Lvals

    out = P[xs]
    sys.stdout.write("\n".join(map(str, out.tolist())) + "\n")


main()
