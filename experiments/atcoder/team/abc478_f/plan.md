# ABC478_F - Min-First Search — plan (complete, closed form, O(N))

## 1. Restatement
- Given a permutation Q of 1..N with Q_1 = 1 (N ≤ 2e5).
- f(T) is the visit order of the procedure: repeatedly take the smallest vertex in the frontier S, append it, and add its unvisited neighbours to S. The procedure starts at vertex 1.
- Count trees on labelled vertices 1..N with f(T) = Q, modulo 998244353.

## 2. Key observations
1. Root the tree at vertex 1. Each vertex v ≠ 1 has a unique parent p(v). The procedure visits p(v) before v, and v enters the frontier exactly when p(v) is visited. Tree ⇒ no duplicates in S.
2. Let pos(x) be the position of x in Q (1-indexed). Then Q is the visit order iff:
   (a) pos(p(v)) < pos(v) for every v ≠ 1; and
   (b) at each step k, the chosen Q_k is the minimum of the frontier. The frontier at step k contains v iff pos(p(v)) < k ≤ pos(v). So (b) ⇔ for every v and every k with pos(p(v)) < k < pos(v): Q_k < v.
3. Condition (b) says: for vertex v at position j, all positions k strictly between pos(p(v)) and j must have Q_k < v. Let g_j = max{k < j : Q_k > Q_j} (the previous greater element position). Then pos(p(v)) must be in [g_j, j−1]. If no previous greater element exists, pos(p(v)) can be any of [1, j−1] (and Q_1 = 1 < v is always below v, so position 1 is always allowed in that case). Set g_j = 1 in that case.
4. Parents are chosen independently for different vertices (the constraints for v only involve p(v)). Each choice gives a distinct tree (a rooted tree determines the parent map). Hence the count is a product:

   **answer = Π_{j=2}^{N} (j − g_j)**, where g_j = position of the previous greater element of Q_j (1 if none).

## 3. Algorithm
1. Read N and Q (1-indexed positions).
2. Compute prev-greater position for each j with a monotonic decreasing stack over values (scan j = 1..N, pop while the stack top value < Q_j, then g_j = stack top position if any else 1; push j).
3. ans = Π_{j=2}^{N} (j − g_j) mod 998244353.
4. Output ans.

Complexity:
- Time: O(N) (monotone stack).
- Memory: O(N).

## 4. Sample 1 check (N=5, Q = 1 3 4 2 5)
- j=2 (value 3): no earlier greater → g=1 → factor 2−1 = 1.
- j=3 (value 4): no earlier greater → g=1 → factor 3−1 = 2.
- j=4 (value 2): previous greater is value 4 at position 3 → g=3 → factor 4−3 = 1.
- j=5 (value 5): no earlier greater → g=1 → factor 5−1 = 4.
- Product = 1·2·1·4 = 8 ✓ (expected 8).

Sample 2 (identity Q = 1..20): every j has no previous greater, so the product is Π_{j=2}^{20} (j−1) = 19!. Expected 868586527 — the coder should confirm this numerically.
Sample 3 (N=30): the expected 910753763 is an end-to-end check of the monotone stack.

## 5. Tricky cases
- N = 1: empty product = 1 (one tree, the single vertex). Input Q = (1).
- Previous-greater ties cannot occur (permutation).
- Q_1 = 1 is always the minimum; it is never a previous greater for any later element, so no g_j = 1 coming from position 1 is misread (the default 1 is the correct value anyway).
- Use modular multiplication with Python ints; keep values reduced mod 998244353.
- Factor (j − g_j) ≥ 1 always, since g_j ≤ j−1.
