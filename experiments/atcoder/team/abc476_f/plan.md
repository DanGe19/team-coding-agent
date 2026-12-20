# ABC476_F - Chebyshev Cafe — plan (complete)

## 1. Restatement
- Grid N×N (1 ≤ N ≤ 1500), cells (r,c), 1-indexed.
- Participants living at (r,c): w(r,c) = (A_r · B_c) mod M, with 1 ≤ A_i, B_j ≤ M−1 and 2 ≤ M ≤ 2e6.
- Travel cost from (s_r,s_c) to target (t_r,t_c): Chebyshev distance max(|dr|,|dc|).
- f(t) = Σ_s w(s)·cost(s,t).
- Answer = XOR over all target cells t=(i,j) of [ f(i,j) + (i−1)·N + (j−1) ].
- Limits: 3 s, 2048 MiB. N² = 2.25e6 targets.

## 2. Key observation: Chebyshev distance = a sum of two absolute values
For integers a,b: max(|a|,|b|) = (|a+b| + |a−b|)/2.
With dr = r_s − i, dc = c_s − j:
- u_s = r_s + c_s, U = i + j → dr + dc = u_s − U.
- v_s = r_s − c_s, V = i − j → dr − dc = v_s − V.
So cost = (|u_s − U| + |v_s − V|)/2 and

  f(i,j) = ( Fu(U) + Fv(V) ) / 2,
  Fu(U) = Σ_x Hu[x]·|x − U|,  Hu[x] = Σ_{s: u_s = x} w(s),
  Fv(V) = Σ_y Hv[y]·|y − V|,  Hv[y] = Σ_{s: v_s = y} w(s).

Each of Fu and Fv is a 1-D weighted absolute deviation, computable for all needed U or V in O(N) with prefix sums. This turns the O(N⁴) naive sum into O(N²) overall.

Integer check: Fu + Fv is always even because the Chebyshev sum is an integer, so `//2` is exact.

## 3. Algorithm
0-indexed internally (i0 = i−1, j0 = j−1, r0, c0 similarly).
1. Build W[r][c] = (A[r]·B[c]) mod M for all r,c (N² values; use int64 with numpy: outer product then `% M`).
2. Hu = bincount over index r+c (range 0 .. 2N−2) with weights W (flatten). Hv = bincount over r−c+(N−1) (range 0 .. 2N−2). Use int64 (np.add.at or bincount on int64 weights cast; totals ≤ N²·M ≈ 4.5e12, exact in float64 too, but prefer int64).
3. For each array H over index x (length L), compute F(x) = Σ_y H[y]·|y − x| for all x in 0..L−1 by prefix sums:
   - cnt = cumsum(H), mom = cumsum(H·y).
   - F(x) = x·cnt[x] − mom[x] + (mom[L−1] − mom[x]) − x·(cnt[L−1] − cnt[x]) (with inclusive prefix at x).
   This gives Fu for each U and Fv for each V+offset.
4. For target (i0,j0): U = i0+j0 (range 0..2N−2) and Vidx = i0−j0+(N−1). f = (Fu[U] + Fv[Vidx]) // 2. Vectorized: f = (Fu[I+J] + Fv[I−J+N−1]) // 2 over N×N index grids.
5. val = f + i0·N + j0 (0-indexed version of (i−1)N+(j−1)).
6. ans = XOR-reduce of val over all cells (np.bitwise_xor.reduce on the flattened int64 array). Output ans.

Complexity:
- Time: O(N²) for W, index grids and XOR; O(N) for the prefix sums. About 2.25e6 elements per big array operation, which numpy handles in well under 1 s.
- Memory: a few N² int64 arrays ≈ 18 MB each; fine.

Pure-Python fallback (if numpy is not allowed): O(N²) with list comprehensions is about 2.25e6 iterations per stage, roughly 2–4 s in CPython; numpy is strongly preferred.

Value ranges: f ≤ N²·M·2N ≈ 1.35e16 fits in int64; val fits; XOR in int64 is fine (keep values non-negative).

## 4. Sample 1 check (N=4, M=19, A=(2,3,1,1), B=(3,4,4,10))
- The statement gives f(1,2) = 176 (1-indexed); the coder should confirm the formula reproduces the full f matrix from the statement (220 176 179 224 / 199 140 136 182 / 212 159 143 178 / 255 215 201 218) before trusting the XOR.
- Expected final answer: 467.
- Quick partial check of the decomposition by hand for (1,2): U = 1+2 = 3 (1-indexed) and V = 1−2 = −1. The coder should check the 0-indexed offsets carefully (use i0,j0 consistently).

## 5. Tricky cases
- N = 1: single cell, f = 0, val = 0, answer 0.
- Offsets: u ranges 0..2N−2, v ranges −(N−1)..(N−1); shift v by N−1 before indexing. Off-by-one here is the most likely bug.
- Weights can be 0 (when A_r·B_c is a multiple of M); that is fine.
- Parity: `(Fu+Fv)` must be even; if not, a shift/index bug exists — assert on samples.
- XOR must be taken over exactly N² values (each cell once).
- Sample 3 (N=20, M=676767) has a large answer (764668547); it is a good end-to-end test for the overflow bounds.
