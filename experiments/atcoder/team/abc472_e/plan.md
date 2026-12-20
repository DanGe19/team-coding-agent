# ABC472_E - Odd Cycle: plan

Status: COMPLETE (sample 1 traced by hand).

## (1) Restatement
- T test cases. Each: simple connected undirected graph with N vertices and M edges.
- Output any simple cycle with an odd number K >= 3 of vertices, given as K and then the vertices in order; or -1 if the graph has none (i.e. it is bipartite).
- Sum of N and sum of M over tests each at most 2e5; T up to 2e5.

## (2) Observations
- O1. A graph has an odd cycle iff it is not bipartite.
- O2. BFS (or DFS) from vertex 1 (connected graph) gives depth d(v). If every edge joins vertices of different depth parity, the graph is bipartite (the parity 2-colouring is proper). So output -1.
- O3. Otherwise some edge (u, v) has d(u) and d(v) of equal parity. In a BFS tree, edge (u, v) is a non-tree edge (tree edges join different parities). Take the tree path u -> LCA -> v and the edge v -> u. This is a simple cycle: the two tree paths meet only at the LCA. Its length = d(u) + d(v) - 2 d(LCA) + 1. Since d(u) + d(v) is even, the length is odd. Since u != v and the path has even length >= 2, the length is >= 3.
- O4. Finding the LCA by climbing: repeatedly move the deeper of the two pointers up to its parent until they meet. Total cost is O(depth) <= O(N).

## (3) Algorithm (per test case)
1. Build adjacency lists. BFS from 1 to get parent and depth.
2. Scan all edges for one with equal depth parity. If none: print -1.
3. Else let u, v be that edge's endpoints. Set a = u, b = v. List P = [] (from u side), Q = [] (from v side).
   While a != b: if depth(a) >= depth(b): append a to P, a = parent(a); else append b to Q, b = parent(b).
   Now a = b = LCA. Cycle = P + [LCA] + reverse(Q) — i.e., u-side vertices up to but excluding LCA, then LCA, then v-side vertices from the LCA down to v. Check: consecutive vertices are tree-adjacent, and the wrap edge v -> u exists.
4. Print K = len(cycle) and the cycle.
- Complexity O(N + M) per test. Total O(sum N + sum M) across tests.

## (4) Walk-through of sample 1 (test cases 1 and 3)
- Test 1: triangle 1-2, 2-3, 1-3. BFS from 1: depth(2)=depth(3)=1, same parity. Edge (2,3) gives u=2, v=3. Climb: depth equal, move a=2 -> 1 (P=[2]); then b=3 -> 1 (Q=[3]); now a=b=1. Cycle = [2] + [1] + [3] = (2,1,3), K=3. Matches the sample output "2 1 3".
- Test 2: 7 vertices, edges 1-2, 2-3, 3-4, 1-4, 4-5, 5-6, 6-7. This is a 4-cycle 1-2-3-4 with a tail 4-5-6-7; it has no odd cycle. BFS depths give a proper 2-colouring, so no edge has equal parities. Output -1. Matches.
- Test 3: 5-cycle 1-2-3-4-5-1. BFS from 1: depth 2 = depth 5 = 1, depth 3 = depth 4 = 2. Edge (3,4) is the first equal-parity edge found: a=3, b=4 both depth 2. Climb: a=3->2 (P=[3]), b=4->5 (Q=[4]), a=2 (depth 1), b=5 (depth 1): equal depth, move a: a=2->1 (P=[3,2]); b=5->1 (Q=[4,5]); now a=b=1. Cycle = [3,2] + [1] + reverse([4,5]) = [3,2,1,5,4]. Matches the sample output.

## (5) Tricky cases
- T up to 2e5: avoid per-test allocation of big arrays; allocate per test sized by N, or reuse. Use fast input (read all tokens once).
- Edges given in either direction (a_i > b_i possible); adjacency must be symmetric.
- N = 3 triangle is the smallest odd cycle; the path length is at least 2.
- Cycle output must list exactly K distinct vertices and the closing edge must exist (it does: it is the input edge).
- Large cycles (up to N vertices) — output length sum is bounded by sum N.
