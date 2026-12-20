# ABC481_F Evil Shortest Path — plan (status: PARTIAL)

## 1. Restatement
Directed multigraph, N <= 2e5 vertices, M <= 2e5 edges, each edge carries digit C in 1..9. For each v = 2..N, find the minimum (as an integer) of the digit string read along a walk from vertex 1 to v, output mod 998244353. Walks may repeat vertices and edges. Vertex 1 reaches every vertex.

## 2. What is established
- Digits are 1..9 (no zeros), so a walk of length L gives an L-digit integer, and any walk shorter than another gives a smaller integer. So the minimum is first attained by the minimum walk length D(v) = BFS distance from 1 to v (unweighted BFS over edge directions), then among walks of exactly length D(v) ending at v, the lexicographically smallest digit string.
- Prefix principle: if W is a lexicographically smallest length-D(v) walk to v, then each prefix of W is lexicographically smallest among walks of the same length to the prefix's endpoint (otherwise replacing the prefix gives a smaller walk to v of the same length). So the optimum can be built layer by layer by length: best[k][u] = lex-smallest digit string over walks of length exactly k from 1 to u.
- Sample 1: from 1: 1->2 (digit 1), 1->3 (digit 1), 3->4 (digit 2), 2->4 (digit 9). D(4)=2; candidates 19 and 12; min 12 ✓. Note: it is min over same-length walks, consistent with the rule.

## 3. What is missing
- An efficient way to get, for every v, the lexicographically smallest string among walks of length exactly D(v). Naive DP over all lengths k up to max D is O(N * maxD) which can be 4e10 in the worst case (a long path). The missing piece is a way to represent and compare these strings in bulk (e.g. via a trie/tree of walk-strings with hashing + binary lifting to compare two candidate strings in O(log N), then a Dijkstra-like or BFS-layer process over (vertex) with string comparison). Not designed yet.
- Candidate idea to test: process vertices in BFS order by distance; for each vertex keep one canonical "best string" node in a tree where each node = (parent node, digit), stored with its length and a hash; compare two candidates by length first and then by lexicographic comparison via binary lifting on the tree with hashes. Must check correctness: the best walk to v of length D(v) may pass through vertices u with D(u) < its prefix length, so the candidate for v must be formed from best-of-length-k states, not only from the single best string at u. This is exactly where the design is incomplete.

## 4. Algorithm
Not finalized. Expected O((N+M) log N) with hashing and binary lifting if the candidate-tree idea holds. Coder must not start until the tester has checked the idea on sample 3 (expected output 9,99,998,...,998244352 — note the output is the value mod p, so the comparison must be on the true integers, not on their residues).

## 5. Tricky cases
- Multi-edges and self-loops (sample 2 has them): self-loops can extend a walk without changing vertex; a self-loop with digit 1 can make a longer walk smaller? No: a longer walk is never smaller, so self-loops matter only for lex ordering at equal length.
- Lexicographic comparison must be on true digit strings, and the modulo applies only to the final output.
- Strings may be ~2e5 digits: never build them explicitly per vertex.
- Ties in strings with equal digits: fine.
