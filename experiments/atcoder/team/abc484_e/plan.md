# ABC484_E: Subsegment Sum Finder (plan, status: COMPLETE)

## 1. Task
Sequence A of length N (1 <= N <= 3e5), entries in [-1e12, 1e12]. Count non-empty contiguous subarrays with sum in [L, R], where -1e18 <= L <= R <= 1e18. Positions count separately. Time limit 2 s.

## 2. Observations
O1. Prefix sums P_0 = 0, P_k = A_1 + ... + A_k. Subarray (i, j] (1 <= i... ) i.e. A_{i+1..j} has sum P_j - P_i, with 0 <= i < j <= N.
O2. Answer = sum over j = 1..N of #{i in [0, j-1] : L <= P_j - P_i <= R}. Equivalently #{i < j : P_j - R <= P_i <= P_j - L}.
O3. Magnitudes: |P_k| <= 3e5 * 1e12 = 3e17, which fits in int64. Thresholds P_j - L and P_j - R - 1 can reach about 1.3e18, which still fits in int64 (limit about 9.2e18). Be careful that P_j - R - 1 does not overflow; Python ints are safe, numpy int64 is also safe here.

## 3. Algorithm
Define G(j, t) = #{i < j : P_i <= t}. Answer = sum over j of [G(j, P_j - L) - G(j, P_j - R - 1)].
Approach (numpy merge-sort counting):
1. Compute P (length N + 1) as int64. Thresholds t1_j = P_j - L and t2_j = P_j - R - 1 for j = 1..N.
2. Compress: sort the unique values of P. Map each P_i and each threshold to a rank via np.searchsorted (side='right' for thresholds, so that "P_i <= t" becomes "rank(P_i) < rank_right(t)"). Then all keys are small integers in [0, N + 1].
3. Count, for each query (j, threshold rank q), the number of earlier elements i < j with rank <= q. Do this with bottom-up merge-sort levels: at level w (block size w), pair blocks [left block of size w | right block of size w]. For each query located in a right block, count elements of the matching left block with rank <= q. Vectorise over all blocks with a block offset (block_id * (N + 2) added to each rank) and one global np.searchsorted on the sorted left halves. Total O(N log^2 N) in numpy, roughly 19 levels of vectorised work.
Alternative: pure-Python Fenwick tree on compressed ranks, O(N log N). About 3e5 * 3 * 20 = 1.8e7 steps, which is likely too slow for 2 s in CPython. Use numpy as above, and measure.

## 4. Sample walk-through
Sample 1 (N = 5, L = -2, R = 3; A = 3 -1 -4 -1 5). P = 0, 3, 2, -2, -3, 2.
For each j, the earlier i with P_j - P_i in [-2, 3]:
- j=1 (P=3): i=0 gives 3. Count 1, subarray (1,1).
- j=2 (P=2): i=0 gives 2 and i=1 gives -1. Count 2, subarrays (1,2), (2,2).
- j=3 (P=-2): i=0 gives -2. Count 1, subarray (1,3). (i=1 and i=2 give -5 and -4.)
- j=4 (P=-3): i=3 gives -1. Count 1, subarray (4,4). (i=0,1,2 give -3, -6, -5.)
- j=5 (P=2): i=0 gives 2, i=1 gives -1, i=2 gives 0. Count 3, subarrays (1,5), (2,5), (3,5). (i=3 and i=4 give 4 and 5.)
Total 1+2+1+1+3 = 8. This matches the expected output 8 and the listed subarrays.
Sample 2 (all zeros, L = R = 0): every prefix equals 0, so every pair counts: C(7, 2) = 21. Matches.

## 5. Tricky cases
- L = R, and very negative or very positive L, R: thresholds can be far outside the range of P; searchsorted handles that.
- All A_i = 0: many equal prefix sums; ties must be handled with side='right' / 'left' correctly.
- Large N with huge sums: use int64, and reduce only the thresholds, not the answer.
- Answer can reach C(N + 1, 2), about 4.5e10: fits in int64 and Python int.
- Check that i ranges over 0..j-1 only (i < j strictly), so each subarray is counted once.
