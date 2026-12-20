# ABC482_G: Degree Harmony 2 (plan, status: PARTIAL)

## 1. Task
T test cases (T <= 10). Each has a simple graph G on N <= 500 vertices, M edges (M up to about 1.2e5 per case; sum of M <= 2e5), and degree caps A_i >= 1 with sum S = sum A_i <= 500. Find the maximum number of edges of a spanning subgraph whose degree at each vertex i is at most A_i. This is the maximum simple b-matching problem. Limits: sum of S^3 over cases <= 500^3. Time limit 2 s, Python.

## 2. Established observations
O1. Reduction to ordinary matching (Tutte / Schrijver gadget): for each vertex v make A_v copies. For each edge e = (u, v) add two nodes e_u, e_v with an edge e_u - e_v, and join e_u to every copy of u and e_v to every copy of v. Let H be this graph. Then max matching(H) = M + (max simple b-matching size). Reason: an edge matched to both sides (c_e = 2) is a chosen edge, and in a maximum matching every edge gadget has c_e >= 1, so the count is exactly M + |F|.
O2. Size problem: H has S + 2M nodes, which is up to about 2.5e5 nodes for one case. General matching (Edmonds blossom) on that size is far too slow in Python.
O3. The complete-bipartite-between-copies model (A_u copies times A_v copies per edge) is NOT a valid replacement: it allows the same edge (u, v) to be used several times in a matching. So it solves the multigraph b-matching problem, not the simple one.

## 3. Missing piece (why PARTIAL)
I have not found an algorithm that uses the S^3 budget (S <= 500) and respects "each edge at most once". Candidate directions, none verified:
(a) Augmenting-path search for simple b-matching directly on G, with blossom contraction. The answer is at most S/2 <= 250, so there are at most 250 augmentations, each costing one search over at most about M edges. This needs a correct blossom rule for b-matchings, which I have not written out.
(b) Shrinking the gadget graph so that it has O(S) nodes, for example by noticing that an edge can only be useful when both endpoints still have spare capacity. I have not shown that such a reduction is exact.
(c) Some other way to use the S^3 hint.
The coder should not start implementing until one of these is settled.

## 4. Checks available
Sample 1 has three cases with expected output 3, 3, 5. Case 1 (N = 4, A = 2 2 1 1, edges 1-2, 1-3, 1-4, 2-3) has the answer 3 from the statement: use edges 1-2, 1-4 and 2-3. A brute force over edge subsets (M <= 12 in the sample) validates any reduction.

## 5. Tricky cases
- A_i up to N - 1 while sum A <= 500, so some vertices can have large caps and others 1.
- M can be close to N(N-1)/2 with tiny S; then the gadget graph is huge but the answer is small. This is the main performance risk.
- A_i >= 1 so no vertex is forced to be excluded.
- Multiple test cases: reset all structures per case.
- Output T lines, one per case.
