# ABC477_E - Wheel Distance — plan (complete)

## 1. Restatement
- Graph with N+1 vertices: cycle 1–2–…–N–1 with edge i–(i mod N)+1 of weight A_i; hub vertex N+1 joined to each i by an edge of weight B_i.
- Q queries (S, T) with S < T ≤ N+1: shortest-path length.
- N, Q ≤ 2e5, weights ≤ 1e9. Answers fit in int64 (≤ ~2e14).

## 2. Key observations
1. A shortest path that does not use the hub is a cycle arc (clockwise or counter-clockwise). Its length = min(cw, C − cw), where C = ΣA and cw = sum of A over the arc from S to T.
2. A shortest path that uses the hub uses it once. Then it is: S → (arc) → a → hub → b → (arc) → T. Its cost is d(S) + d(T), where d(x) = dist(x, hub) in the full graph (taking the min over a and b separately; the two arcs may be walks, but the min is still a valid walk, so this is exact).
3. Hence **answer(S,T) = min( cycle_only(S,T), d(S) + d(T) )**, and if T = N+1 the answer is simply d(S).

## 3. Algorithm
1. Compute d(x) for all x in 1..N (and d(N+1)=0) as the single-source shortest distance from the hub. Options:
   - Dijkstra with heapq from vertex N+1 on the graph with N cycle edges and N hub edges (O((N) log N)).
   - Or O(N) two-sweep relaxation around the cycle: initialize d[x] = B[x]; repeat two full sweeps clockwise (d[x] = min(d[x], d[x−1] + A[x−1])) and two counter-clockwise (d[x] = min(d[x], d[x+1] + A[x])) over the cyclic array. Two loops in each direction suffice for a cycle.
2. Prefix sums over A (1-indexed): P[k] = A_1 + … + A_k, C = P[N].
3. For query (S,T) with T ≤ N:
   - cw = P[T−1] − P[S−1] (sum of A_S … A_{T−1}); other = C − cw.
   - ans = min(cw, other, d[S] + d[T]).
4. For query with T = N+1: ans = d[S].
5. Output answers, one per line.

Complexity:
- Time: O(N log N) with Dijkstra or O(N) with the sweep; O(1) per query after precomputation.
- Memory: O(N).

Python: read with sys.stdin.buffer; use a list for d. Dijkstra on 2e5 nodes is fine within 2 s if heapq is used directly.

## 4. Sample 1 walk-through (N=5, A=(1,3,4,2,5), B=(5,2,4,3,7))
- d(1) = min(B1=5, via 2: A1+B2=1+2=3, via 4 and 5 …) = 3. d(2) = 2. d(4) = 3. d(5) = min(7, A4+B4 = 2+3 = 5, …) = 5. d(3) = 4 (B3).
- Query (2,5): cw = A2+A3+A4 = 3+4+2 = 9, other = C − 9 = 15−9 = 6, d(2)+d(5) = 2+5 = 7. min = 6. ✓ expected 6.
- Query (5,6): T = N+1 = 6 → ans = d(5) = 5. ✓ expected 5.
- Query (1,4): cw = A1+A2+A3 = 8, other = 15−8 = 7, d(1)+d(4) = 3+3 = 6. min = 6. ✓ expected 6.

## 5. Tricky cases
- Use int64/Python int: sums up to 2e5·1e9 = 2e14 (Python ints fine).
- The cycle wraps: the arc S→T clockwise is A_S…A_{T−1} (since T > S); the other arc is everything else. Do not forget the edge N→1 (weight A_N) — it is included in the "other" arc via C − cw.
- T = N+1 must be handled separately (no cycle arc to N+1).
- d(x) uses the hub edges and cycle edges together; do not compute d only from B.
- Multiple queries may repeat; no state changes between queries.
