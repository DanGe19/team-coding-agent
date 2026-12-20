# ABC477_F - Count Cells in a Window — plan (complete)

## 1. Restatement
- Grid N × M (N, M ≤ 2e5). Row i is black on columns [L_i, R_i].
- Q ≤ 2e5 queries: count black cells in rows [A,B] and columns [C,D].
- Limits: 3 s, 1024 MiB. Answers ≤ N·M ≤ 4e10 (int64).

## 2. Key reduction
Let g_i(x) = number of black cells in row i with column ≤ x = clamp(x − L_i + 1, 0, len_i), len_i = R_i − L_i + 1.
Then the answer = Σ_{i=A}^{B} ( g_i(D) − g_i(C−1) ).

Define G(x) = Σ_{i=A}^{B} g_i(x). Answer = G(D) − G(C−1). Both are evaluated offline at "time" x.

g_i(x) is piecewise linear in x:
- x < L_i: 0.
- L_i ≤ x ≤ R_i: x − L_i + 1 → coefficient a_i = 1, constant b_i = 1 − L_i.
- x > R_i: len_i → a_i = 0, b_i = len_i.
So g_i(x) = a_i·x + b_i with (a,b) changing at two events per row.

## 3. Algorithm (offline sweep over x = column index)
1. Events: at x = L_i set (a_i, b_i) = (1, 1−L_i); at x = R_i + 1 set (a_i, b_i) = (0, len_i). Start with all zeros.
2. Two Fenwick trees over row index 1..N: FA (sum of a_i) and FB (sum of b_i).
3. Queries become (x, A, B, sign): for each query add +1 at x = D and −1 at x = C−1 (skip x = 0, which gives 0).
4. Sweep x from 1 to M: apply all events with position x (point update: FA += Δa, FB += Δb at row i); then answer all query-events at x: G = x·(FA(B) − FA(A−1)) + (FB(B) − FB(A−1)); accumulate ans[q] += sign·G.
5. Output ans in query order.

Complexity:
- Time: O((N + M + Q) log N). Events: 2N point updates (each updates two trees: about 4N·log N). Query events: 2Q, each with 4 prefix queries. About 2e6·18 ≈ 4e7 elementary steps in total — too slow for CPython at a 3 s limit if done naively.
- Memory: O(N + Q).

Python performance notes:
- Combine FA and FB into one Fenwick tree that stores pairs, or store two flat lists and inline the loops (no function calls). The two trees can share the same index loop.
- Sort query events by x with bucket lists (list of lists of size M+2) rather than sorting tuples.
- The coder should measure: if it is slow, consider replacing Fenwick by a sqrt-decomposition over rows (O(1) update, O(√N) query), or using numpy for the batch of prefix queries.

## 4. Sample 1 walk-through (N=3, M=6; rows: [2,4], [1,1], [4,6])
- Query 1: A=1,B=2,C=1,D=4. g_1(4)−g_1(0) = 3 (cols 2,3,4); g_2(4)−g_2(0) = 1 (col 1). Total 4 ✓.
- Query 2: A=2,B=3,C=3,D=6. Row 2 = [1,1] has 0 cells in cols 3..6 (g_2(6)−g_2(2) = 1−1 = 0). Row 3 = [4,6]: g_3(6)−g_3(2) = 3 − 0 = 3. Total 3 ✓.
- Query 3: A=1,B=1,C=5,D=6. Row 1 = [2,4]: g_1(6)−g_1(4) = 3−3 = 0 ✓ expected 0.

## 5. Tricky cases
- C = 1 means x = C−1 = 0: contributes 0 (no events at x=0).
- Row segments can be single cells (L = R); the event at x = R+1 = L+1 must still be processed.
- Events at the same x: apply all updates before answering queries at that x.
- Use int64 (Python int is fine); answers up to 4e10.
- Rows with L_i = 1 are active from x=1.
