# ABC472_F - Centroid of a Slice: plan

Status: COMPLETE (sample 1 query 1 checked by hand; the other queries and sample 2 are for the tester).

## (1) Restatement
- Convex polygon P with N vertices (N <= 3e4), CCW, integer coordinates |x|,|y| <= 5e5.
- Q queries (Q <= 2e5). Each gives non-adjacent vertices u != v. The chord u -> v splits P; P' is the part to the RIGHT of the directed line u -> v. Output the centroid (area-weighted) of P'.
- Tolerance 1e-6 relative or absolute.

## (2) Which part is P'
- Going CCW from u to v gives the chain u, u+1, ..., v. Closing with the chord gives a CCW polygon, whose interior is on the left of v -> u, i.e. on the right of u -> v. So P' = polygon (u, u+1, ..., v) in CCW order (indices mod N).
- Check on sample 1, query (2,4): chain 2,3,4 = (1,3),(-3,2),(-1,-2), matching the statement. Query (5,3): chain 5,1,2,3 = (2,-1),(4,1),(1,3),(-3,2), matching the statement.

## (3) Formulas
- For each edge e from vertex k to k+1 (mod N): cr_k = x_k y_{k+1} - x_{k+1} y_k; cx_k = (x_k + x_{k+1}) cr_k; cy_k = (y_k + y_{k+1}) cr_k.
- For a polygon with vertices p_0..p_{m-1} (CCW): 2*Area = sum of cr; Centroid_x = sum(cx) / (3 * 2*Area); Centroid_y = sum(cy) / (3 * 2*Area).
- Chain polygon (u..v): edges u..v-1 (cyclic) plus the closing edge v -> u with cr_vu = x_v y_u - x_u y_v, cx_vu = (x_v + x_u) cr_vu, cy_vu similarly.
- So 2A = (sum cr over chain edges) + cr_vu; Cx_num = (sum cx over chain edges) + cx_vu; Cy_num similarly; answer = (Cx_num / (3 * 2A), Cy_num / (3 * 2A)).

## (4) Algorithm
1. Read polygon (0-indexed vertices). Build prefix arrays over a doubled edge list of length 2N: PCR[t], PCX[t], PCY[t] = sums of cr, cx, cy over edges 0..t-1 (edge index mod N).
2. For each query (u, v) (convert to 0-indexed, i = u, j = v): if j < i, set j += N. The chain edges are i..j-1; their sums are PC[j] - PC[i].
3. Add the closing-edge terms, divide, output with enough digits (e.g., 15).
- Per query O(1); precomputation O(N); total O(N + Q).

## (5) Exact arithmetic (important)
- Coordinates up to 5e5: cr up to ~5e11, cx up to ~1e12 per edge; prefix sums over 6e4 edges reach ~1e17-1e22. Floats lose precision on differences of large prefix sums (catastrophic cancellation).
- Use Python ints for all prefix sums and differences (exact). Divide only at the end: Python int/int true division is correctly rounded. Output as floats with 15 decimals.

## (6) Walk-through of sample 1, query (2,4)
- Edges of the whole pentagon are not needed for this query; chain is vertices 2,3,4 (1-based): (1,3), (-3,2), (-1,-2).
- Edge (1,3)->(-3,2): cr = 2 + 9 = 11, cx = -2*11 = -22, cy = 5*11 = 55.
- Edge (-3,2)->(-1,-2): cr = 6 + 2 = 8, cx = -4*8 = -32, cy = 0.
- Closing edge (-1,-2)->(1,3): cr = -3 + 2 = -1, cx = 0, cy = 1*(-1) = -1.
- 2A = 11 + 8 - 1 = 18. Cx_num = -22 - 32 + 0 = -54; Cx = -54/54 = -1. Cy_num = 55 + 0 - 1 = 54; Cy = 54/54 = 1.
- Output (-1, 1). Expected -1.000000000000000 1.000000000000000. OK.

## (7) Tricky cases
- Query with u > v (wrap-around): handled by j += N.
- Chain with only 3 vertices (triangle) and with N-1 vertices (near-whole polygon); u and v are non-adjacent, so the chain has at least 3 vertices and the other side has at least 3 as well.
- The polygon is CCW; do not reverse it. Area is positive for chains.
- Input can be negative coordinates: Python ints handle signs; the division sign follows the numerator.
- Q = 2e5: read all input at once; build output with a list and join.
