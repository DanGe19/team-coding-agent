# ABC477_G - Frequency Query on Tree — plan (algorithm complete; CPython speed is a serious risk)

## 1. Restatement
- Tree with N ≤ 2e5 vertices, each vertex i has a label x_i in 1..N.
- Q ≤ 2e5 queries (s < t, a ≤ b): let f(y) = number of vertices with label y on the path s–t. Count the integers y with a ≤ f(y) ≤ b.
- Only labels that occur on the path can have f(y) ≥ 1, and a ≥ 1, so the answer = number of labels y with a ≤ f(y) ≤ b among those on the path.

## 2. Key structure
- Count of labels with frequency f on the current set: cntF[f] = number of labels y with freq(y)=f. Answer = Σ_{f=a}^{b} cntF[f].
- Maintain under a set of vertices (the path) that changes by adding/removing one vertex at a time: adding vertex with label x does cnt[x]++ → cntF[cnt−1]−−, cntF[cnt]++; removing is the reverse. Each update is O(1).
- Range sum of cntF over [a,b]: keep a sqrt decomposition over f (block size ≈ √N) with block sums, so each update is O(1) and each query is O(√N). Or a Fenwick tree (O(log N) update and query).

## 3. Path-set technique: Mo's algorithm on the tree
- Euler tour (length 2N) with in-times tin and out-times tout. Each path (s,t) corresponds to a contiguous range of the Euler sequence:
  - Let w = lca(s,t). If w = s: range [tin[s], tin[t]] (with tin[s] ≤ tin[t]).
  - Otherwise: range [tout[s], tin[t]] (with tin[s] < tin[t]) and the path additionally includes w.
- Toggle trick: when scanning the Euler sequence, toggle vis[v] for the vertex at each position; a vertex is "in the set" iff it was toggled an odd number of times. Adding/removing v is done when vis[v] flips. The set then = path vertices except w; add w manually when needed (w is counted once, no parity issue).
- Mo's ordering: sort queries by (block of l, r) with block size ≈ (2N)/√Q (use the standard odd-even trick). Total pointer movement O(N√Q).
- For each query, after building the set, the answer = Σ_{f=a}^{b} cntF[f] (with the lca added/removed if needed).

Complexity:
- Time: O(N·√Q) pointer moves (≈ 4e5 × 450 ≈ 2e8 in the worst case, Euler length 2N); each move O(1) with a few list operations; plus O(√N) per query for the block-sum query (≈ 2e5 × 450 ≈ 9e7).
- Memory: O(N).

**Speed warning**: 2e8 pointer moves in CPython is far beyond a 3 s limit. The algorithm is correct but will almost certainly TLE in CPython. Recommend the coder: (a) write the cleanest possible inlined loops, (b) measure on a worst-case input (N = Q = 2e5, path-like tree), (c) if it TLEs, report this to the planner/team lead rather than silently accepting it. No better known technique was found in this plan.

## 4. Sample 1 walk-through (path 1–2–3–4–5; labels 1,2,3,1,2)
- Query (1,5,1,2): path vertices 1..5 with labels 1,2,3,1,2 → freq: 1→2, 2→2, 3→1. Labels with f in [1,2]: all three → 3 ✓ (expected 3).
- Query (1,4,2,3): labels on path 1..4: 1,2,3,1 → freq 1→2, 2→1, 3→1. f in [2,3]: only label 1 → 1 ✓ (expected 1).
- Query (3,5,1,1): labels 3,1,2 → all freq 1 → count with f=1: 3 ✓ (expected 3).
- Query (2,4,2,5): labels 2,3,1 → all freq 1; f in [2,5]: 0 ✓ (expected 0).

## 5. Tricky cases
- s and t may be ancestor/descendant: the lca equals s or t; handle the "w = s" case separately.
- Labels x_i in 1..N; cnt arrays of size N+1; cntF of size N+2 (frequencies up to N).
- a and b may exceed the path length; then the sum just counts what exists (may be 0).
- Queries are on s<t, so no s=t special case; still handle s=t for safety if it appears.
- The lca must be computed (binary lifting or Euler + sparse table); it is also needed to choose the Euler range.
- Re-initialize cnt and vis between queries only through Mo's pointer moves (do not reset arrays per query).
