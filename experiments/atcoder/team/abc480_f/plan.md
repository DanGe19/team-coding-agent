# ABC480_F Cake Cutting — plan (status: COMPLETE)

## 1. Restatement
N <= 20 cakes, sizes A_i <= 1e9, M <= 100 people, S = sum A_i divisible by M, T = S/M. Cutting a cake into two real pieces costs 1 operation. Find the minimum number of cuts so the pieces can be partitioned into M groups each summing to T.

## 2. Key observation (reduction to components)
Model the final pieces as a bipartite graph between original cakes and the M people: cake i connects to person p if some piece of cake i goes to p. If cake i is split into k_i pieces, it has degree up to k_i, cuts = sum (k_i - 1) = E - N where E = number of cake-person edges (each piece to a distinct person, pieces going to the same person can be merged for free, so we assume each cake-person pair has at most one edge).
Minimizing E is maximizing the number of connected components c of this bipartite graph (a forest realizes each component with |C|+k_C-1 edges). Each component is a set of cakes C together with k_C people, and it is feasible iff sum(C) = k_C * T. Since the k_C sum to M and cakes total M*T, the components correspond to a partition of the cakes into subsets whose sums are positive integer multiples of T.
Therefore: answer = M - c_max, where c_max = maximum number of parts in a partition of {1..N} into subsets, each with sum divisible by T (sum*M divisible by S, i.e. sum mod T = 0).
(Check: E = N + M - c, cuts = E - N = M - c.)

## 3. Algorithm (subset DP, N <= 20)
1. Compute sumMask[mask] for all 2^N masks (incremental: sumMask[mask] = sumMask[mask & (mask-1)] + A[lowbit index]).
2. good[mask] = (mask != 0) and (sumMask[mask] * M % S == 0). (Equivalent to sum divisible by T.)
3. f[0] = 0. For mask >= 1: f[mask] = max over i in mask of f[mask ^ (1<<i)], plus 1 if good[mask].
   Justification: any partition into good blocks can be ordered as consecutive blocks; count of "good prefixes" in an ordering equals the number of blocks, and a prefix-based DP over single-element extensions captures the maximum number of good prefixes over all orderings. Each prefix sum being good for each cut is exactly the block boundary condition (differences of good sums are good).
4. c_max = f[full]. Answer = M - c_max.
Complexity: O(N * 2^N) = 20 * 1e6 = 2e7 basic operations. In Python this is too slow as a plain loop; use numpy: process masks in increasing popcount or in increasing order with vectorization by bit: for each bit i, f over masks with bit i set can be computed from f[mask^(1<<i)] only after lower masks are finished, so vectorize by popcount layers, or do it with the standard trick: f[mask] = max_i f[mask without i] requires ordering by mask value; numpy over layers of popcount (each layer depends only on the previous layer) works: layer k masks, gather f over (mask ^ bit) for each bit, take max. ~20 layers * 20 bits vectorized gathers.
Alternatively a pure Python loop over 2e7 is ~10-15 s: avoid.
Sums: sumMask fits int64 (<= 20e9).

## 4. Sample walk-through
Sample 1: N=2, M=3, A=(7,23), S=30, T=10.
Masks: {7}: sum 7, not multiple of 10 → not good. {23}: 23 → not good. {7,23}: 30 → good.
f[{7}]=0, f[{23}]=0, f[{7,23}] = max(f[{23}], f[{7}]) + 1 = 1. c_max=1. Answer = M - c_max = 3 - 1 = 2. ✓ (Expected 2.)
Sample 2: N=4, M=2, A=(1234,123,12,1), S=1370, T=685. Good masks: full (1370=2T) only (no subset sums to 685 or 1370 except full: 1234+123=1357, 1234+12+1=1247, 123+12+1=136, 1234+... no 685). c_max=1 → answer 2-1 = 1 ✓.

## 5. Tricky cases
- M = 1: T = S; the full set is the only good set needed; c_max=1; answer 0. Output 0.
- Subset sums up to 20e9 and sumMask*M up to 2e12: no overflow in Python/int64.
- N = 1: f[{1}] = 1 (good since A_1 = T*M? only if A_1 divisible by T; with M people and one cake, S = A_1 and T = A_1/M, so sum = M*T is good) → c=1, answer M-1 (cut into M pieces). Must hold: good[full] always true.
- Cakes equal to T exactly: good singleton, reduces answer.
- Duplicate sizes: no special handling.
- Do not count the empty set as a part.
