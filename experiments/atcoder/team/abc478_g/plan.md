# ABC478_G - Division Point Hull — plan (complete; performance moderate risk)

## 1. Restatement
- N points P_i = (X_i, Y_i), 2 ≤ N ≤ 1e5, |X|,|Y| ≤ 1e7. Integers 1 ≤ p < q ≤ 10.
- Q_{i,j} = point dividing P_i P_j internally in ratio p:q, defined for 1 ≤ i < j ≤ N:
  **Q_{i,j} = (q·P_i + p·P_j) / (p+q)** (closer to P_i since p < q; verified on sample 1: Q_{1,2} = (2·(−2,4) + (1,1))/3 = (−1, 3) ✓).
- Output the area of the convex hull of all Q_{i,j} (i<j) as an irreducible fraction x/y.
- Limits: 4 s, 1024 MiB.

## 2. Key observations
1. Scale by s = p+q to keep integers: define R_{i,j} = q·P_i + p·P_j (integer). The hull of R is s times the hull of Q, so area(Q-hull) = area(R-hull) / s².
2. The pair set {(i,j): i<j} is split by divide and conquer on the index range. For a node with range [lo,hi], mid, children L = [lo,mid], R = [mid+1,hi], every cross pair (i ∈ L, j ∈ R) has i < j, and these are exactly the pairs (i<j) with i in L and j in R. So the set of cross points is {q·P_i + p·P_j : i ∈ L, j ∈ R} = q·(points of L) + p·(points of R) — a full Minkowski-type sumset.
3. Hull of a sumset of two sets = q·hull(L) + p·hull(R) (Minkowski sum of scaled convex polygons). Its vertices are sums of vertices, computed by merging edge vectors in angular order in O(|hull L| + |hull R|).
4. Every pair (i<j) belongs to exactly one D&C node (the node where i and j are split), so **hull(R-set) = hull of the union over all nodes of Minkowski sums**. It is enough to take the union of the vertices of those Minkowski sums and take the convex hull of that candidate set.

## 3. Algorithm
1. Compute the convex hull H(node) of P over each D&C node range (bottom-up): H(node) = hull(H(left) ∪ H(right)). Merge by a monotone-chain hull on the (small) union of child hulls.
2. For each internal node with children L, R:
   - Compute M = q·H(L) ⊕ p·H(R) (Minkowski sum: scale each hull by q resp. p, then merge the two edge sequences sorted by angle; start from the lowest-then-leftmost vertices of each polygon).
   - Add all vertices of M to a global candidate list C.
   - (Degenerate hulls: a single point or a segment are fine in Minkowski sum with the same routine.)
3. Compute the convex hull of C (monotone chain, integer coordinates; exact arithmetic).
4. Let A2 = twice the area of that hull (shoelace on integers). Then area = A2 / (2·s²). Reduce: g = gcd(A2, 2·s²); output (A2/g) and (2·s²/g). If A2 = 0 output "0 1".

Complexity:
- Hull size per node ≤ node size; total candidate points Σ_nodes (|H(L)|+|H(R)|) ≤ O(N log N) ≈ 1.7e6 worst case (typical inputs much smaller). Sorting/hulling C is O(|C| log |C|).
- Time: O(N log² N) worst case; CPython may take a few seconds on adversarial inputs (many hull vertices). Use integer arithmetic only.
- Memory: O(N log N) candidate points in the worst case.

Performance note: prefer to filter candidates early (e.g., hull each node's Minkowski sum before appending, or dedupe), since the final hull step is the main cost in Python.

## 4. Sample 1 check (N=4, p=1, q=2, s=3)
- Points: P1=(−2,4), P2=(1,1), P3=(−3,−2), P4=(4,0).
- Pairs (i<j) give Q_{1,2}=(−1,3), Q_{1,3}=(−7/3,2), Q_{1,4}=(0,8/3), Q_{2,3}=(−1/3,0), Q_{2,4}=(2,2/3), Q_{3,4}=(−2/3,−4/3) (matches the statement).
- Hull is the pentagon Q12, Q13, Q34, Q24, Q14 with area 59/6. Expected output "59 6".
- In scaled coordinates R = 3Q: the hull area scaled by 9 and A2 = 2·(59/6)·9 = 177. Then area = 177/(2·9) = 59/6 ✓ (so the coder should expect A2 = 177 in the scaled computation).

Sample 2 (N=3, p=3, q=4): expected "0 1" (the hull is degenerate, area 0).
Sample 3 (N=10, p=5, q=7): expected "6746232144385823 48"; use as end-to-end test.

## 5. Tricky cases
- N = 2: single pair, hull is a single point → area 0 → "0 1".
- All pairs collinear → area 0.
- Duplicate points P_i = P_j: Q_{ij} = P_i; allowed, no special handling needed (Minkowski with duplicates is fine if the hull routine removes collinear/duplicate points).
- Scaling by q and p: keep everything as integers (R = q·P_i + p·P_j); never use fractions in the hull.
- Minkowski sum start vertex: choose the bottom-most (then left-most) vertex of each polygon, then merge edges by polar angle; handle polygons with 1 or 2 vertices.
- Area fraction: 2·s² ≤ 200 denominator; reduce with gcd; output numerator and denominator as in the sample ("59 6").
- Overflow: coordinates ≤ (q+p)·1e7 ≈ 2e8, cross products ≈ 4e16 fit in int64; Python ints are safe regardless.
