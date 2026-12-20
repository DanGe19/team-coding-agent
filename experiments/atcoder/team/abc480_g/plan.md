# ABC480_G Zonal Score Minimization — plan (status: COMPLETE, needs tester check of the length bound claim)

## 1. Restatement
Given positive integers A_1..A_N (N >= 2, N <= 2e5, A_i <= 1e9). Split A into contiguous blocks, each of length >= 2. Minimize the sum over blocks of (max - min). Output the minimum.

## 2. Observations
- dp[i] = min cost to split prefix of length i. dp[0] = 0. dp[i] = min over j in [0, i-2] of dp[j] + (max(A[j+1..i]) - min(A[j+1..i])).
- Naive O(N^2) is too slow.
- Length of blocks is NOT bounded by a small constant (counterexample: 1 10 1 10 has optimum 9 as a single block; any split into blocks of length <= 3 is impossible or costs 18). So an unbounded block length must be handled. Tester: verify on random small arrays that the O(N^2) DP is the reference.

## 3. Algorithm (O(N log N) with monotonic stacks + segment tree)
Maintain for each j in [0, i-1] the value V_j = dp[j] + max(A[j+1..i]) - min(A[j+1..i]) for the current i (block cost is max - min: max enters with +, min with -). Then dp[i] = min over j in [0, i-2] of V_j (the j = i-1 block would have length 1, excluded). Process i from 1 to N:
1. Add new index j = i-1 to the structure with V_{i-1} = dp[i-1] + A_i - A_i = dp[i-1] (block of single element A_i has max=min, contributes 0; but it is used only when i'>i, fine).
2. Min-stack (ranges of j sharing the same min(A[j+1..i])): while the top range has min value old > A_i, pop it and range-add V_j += (old - A_i) over that range (min decreases, so -min increases V). Merge popped ranges into one range with min = A_i.
3. Max-stack (ranges sharing the same max): while the top range has max value old < A_i, pop it and range-add V_j += (A_i - old) over that range (max increases, +max increases V). Merge into one range with max = A_i.
4. Push the merged ranges back on both stacks, including the new index j = i-1 as its own range before merging (its min = max = A_i).
5. dp[i] = min of V over j in [0, i-2] (range min query on segment tree; for i = 1 there is no valid j so dp[1] = INF).
Segment tree with range add and range min over N+1 leaves. Total range updates amortized O(N) (each stack pop = one update), so O(N log N).
Final answer dp[N].
Python: about 2e5 * (few segment tree ops) with lazy segment tree: possibly 3-6 s in pure Python. Mitigations: iterative (non-recursive) lazy segment tree with arrays, or use the fact that the query range is a prefix [0, i-2] (can use a Fenwick-like structure? range-add + prefix-min is not Fenwick-friendly; keep segment tree). Coder should write an iterative lazy segment tree with flat lists.
Alternative to try if too slow: the answer can be computed by a different DP with convex hull? Not known; keep segment tree.

## 4. Sample walk-through
Sample 1: A = 1 3 6 8 9, expected 5. Option: blocks (1,3) and (6,8,9): costs 2 + 3 = 5.
DP: dp[0]=0. dp[2]: block [1,3] cost 2 → dp[2]=2. dp[3]: blocks [1,3,6]=5 (j=0) or j=1: dp[1] invalid → dp[3]=5. dp[4]: j=0: [1,3,6,8]=7; j=2: dp[2]+ (8-6)=4 → dp[4]=4. dp[5]: j=0: 8; j=2: dp[2] + (9-6)=2+3=5; j=3: dp[3] + (9-8)=5+1=6 → dp[5]=5. ✓ matches expected 5.
Sample 3: 10 480 10 480 480 10 480 expected 470: whole-array block cost 470 is the optimum (checks the segment-tree ranges with big max-min).

## 5. Tricky cases
- N = 2: single block only, answer A_2-A_1 absolute value difference (max-min).
- All equal: answer 0.
- Strictly increasing: pairs of consecutive elements cost sum of differences; whole block cost max-min which is smaller only when it is the sum-saving case.
- Values up to 1e9, sums up to 2e5 * 1e9 = 2e14: Python int fine.
- Stack update when several equal values: use strict comparisons consistently so ranges are not lost.
- j index mapping: j ranges 0..N-1; V_j defined only after element j+1 is added; keep V_j = INF for j not yet valid (or add at the right time).
