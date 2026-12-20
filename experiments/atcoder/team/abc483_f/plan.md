# ABC483_F: Sum of Mod of Linear (plan, status: COMPLETE, performance risk noted)

## 1. Task
N <= 5e5 pairs (A_i, B_i) with 0 <= A_i < B_i <= 5e5. Q <= 2e5 queries x in [0, 5e5]. For each x print f(x) = sum over i of ((x + A_i) mod B_i). Time limit 2.5 s.

## 2. Observations
O1. f(0) = sum A_i, because A_i < B_i.
O2 (difference). For each i, the value (x + A_i) mod B_i rises by 1 per step, except at steps where (x + A_i) is a multiple of B_i, where it falls by B_i - 1. So going from x - 1 to x, term i changes by +1 if B_i does not divide (x + A_i), and by 1 - B_i if it does. Hence
f(x) = f(x - 1) + N - sum over i with B_i | (x + A_i) of B_i, for x >= 1.
O3. The hit condition B_i | (x + A_i) means x ≡ -A_i (mod B_i). So each i contributes B_i to a "subtract" array at x = r_i, r_i + B_i, ..., up to X = 5e5, where r_i = (-A_i) mod B_i.

Check on sample 1: N = 3, A = (1, 2, 0), B = (3, 5, 1). f(0) = 3. For x = 1: hits are i = 1? (1+1) mod 3 = 2, no; (1+2) mod 5 = 3, no; B_3 = 1 always hits. So the subtraction is 1 and f(1) = 3 + 3 - 1 = 5. Matches the expected 5. Sample 2 (N = 3, A = (2, 5, 0), B = (3, 7, 9)): f(0) = 7; for x = 1, the hit is i = 1 with B = 3, so f(1) = 7 + 3 - 3 = 7, which matches the direct value 0 + 6 + 1 = 7.

## 3. Algorithm
1. Read input. Set X = max query x (at most 5e5).
2. Compute f(0) = sum A_i.
3. Build sub[x] for x in [1, X]: sub[x] = sum over i with (x + A_i) mod B_i = 0 of B_i. Group the terms by (B, r) with r = (-A) mod B, with count c, so that a group contributes c * B at every x ≡ r (mod B).
4. Prefix sum: f(x) = f(x - 1) + N - sub[x] for x = 1..X.
5. Answer each query with f(x).

## 4. Complexity and the risk
Event count without grouping is sum over i of X/B_i, which is huge when many B_i are small (for example N = 5e5 with B_i = 2 gives about 1.25e11). Grouping by (B, r) bounds the work better. For each distinct modulus b, cost is min(X, (X/b) * D_b), where D_b is the number of distinct residues among the terms with B = b. Taking the better of the two per b, the worst case is about X * sqrt(2N), roughly 5e5 * 1000 = 5e8 element operations. Implementation in numpy:
- for a small b where it is cheaper: build an array of length b with the cumulative residue counts, then add b * cnt[(-x) mod b] over all x in one vectorised step;
- for a large b: use np.bincount over event positions, chunked, to add the sub contributions.
This is probably fine with numpy, but it is the main time risk in Python. The coder should measure on a worst-case-style input (many distinct small B values) before settling on it.
Alternative to avoid the worst case: answer the queries directly. For each small b, f_small(x) += G_b[x mod b] for the queries (vectorised gather over Q, about 1000 gathers of size 2e5). For large b, the event method over x in [0, 5e5] as above. Pick the split point S around sqrt(N).

## 5. Tricky cases
- B_i = 1 always hits (A_i = 0), so each such term subtracts 1 per step: the formula handles it.
- x up to 5e5 while B_i up to 5e5: a term can hit at most once for large B.
- Values: f(x) can reach N * 5e5 = 2.5e11, so use int64.
- Duplicate (B, A) pairs: grouping handles them.
- Output Q lines in query order.
