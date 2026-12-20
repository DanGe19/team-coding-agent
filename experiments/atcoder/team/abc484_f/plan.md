# ABC484_F: Make them monochrome (plan, status: COMPLETE)

## 1. Task
N, Q <= 3e5. Array A of N values, each in {-1} ∪ [1, 1e6] (never 0). Queries: type 1 "1 i x" sets A_i = x (x in {-1} ∪ [1, 1e6], x != 0); type 2 "2 l r" asks whether the subarray A_l..A_r can be made all equal, where each -1 may become any positive integer. Print Yes or No per type-2 query. Time limit 2 s.

## 2. Observations
O1. Each -1 is a free wildcard. Every other value in the range is positive and fixed. A wildcard can take any positive integer, so the subarray can be made constant iff all fixed (positive) values in the range are equal. If the range has no fixed value, the answer is Yes.
O2. Since A_i != 0, negative entries are exactly -1 (wildcards). So "fixed" means A_i > 0.
O3. Equivalent test: among positive values in [l, r], max == min (or there are none).

## 3. Algorithm
Segment tree over positions 1..N. Each node stores mn = minimum positive value in its range (INF if none) and mx = maximum positive value (0 if none).
- Merge: mn = min(mn_left, mn_right), mx = max(mx_left, mx_right).
- Leaf: if A_i > 0, mn = mx = A_i; else mn = INF, mx = 0.
- Point update (type 1): set the leaf and recompute its ancestors. O(log N).
- Range query (type 2): iterative bottom-up query over [l, r], combining mn and mx. Answer Yes iff mx == 0 or mn == mx.
Complexity: O((N + Q) log N). Implementation: iterative segment tree with two flat lists (size 2 * size), size a power of two. Read all input at once with sys.stdin.buffer.

Performance note: about 3e5 queries times about 2 * 19 node visits, plus updates, is around 1e7 Python-level steps. That may take close to 2 s. Keep the inner loops tight (local variable aliases, no function call per node). If it is too slow, combine mn and mx into one encoded integer or use a single list of tuples; measure first.

## 4. Sample walk-through
Sample 1 (N = 8): A = (5, -1, 3, -1, 2, 3, 4, 5).
- Query "2 3 6": positives in [3, 6] are 3, 2, 3. mn = 2, mx = 3, not equal. Output No.
- Update "1 5 -1": A_5 = -1.
- Query "2 3 6": positives are 3, 3. mn = mx = 3. Output Yes.
- Update "1 7 5": A_7 = 5. Query "2 7 8": positives are 5, 5. Output Yes.
- Query "2 1 8": positives 5, 3, 3, 5. mn = 3, mx = 5. Output No.
- Updates "1 3 5" and "1 6 -1": A = (5, -1, 5, -1, -1, -1, 5, 5). Query "2 1 8": all positives are 5. Output Yes.
Output: No, Yes, Yes, No, Yes. Matches the expected output.

## 5. Tricky cases
- Range with only -1 values: no fixed value, answer Yes.
- Single element range (l = r): always Yes.
- Updates that set a value to -1 (wildcard) or replace a fixed value: the tree must reflect the new state, including removal of a previously fixed value (leaf becomes INF / 0).
- Values up to 1e6, so use int with INF = a large number such as 10**9.
- Type 1 with x = the same value already there: harmless.
