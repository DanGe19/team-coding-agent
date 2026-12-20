# ABC482_E: Diameter Endpoint Colors (plan, status: COMPLETE)

## 1. Task
Tree T with N vertices (2 <= N <= 2e5), colour C_v in [1, N] per vertex. Count pairs u < v with C_u = C_v and dist(u, v) = D, where D is the tree diameter (in edges). Time limit 2 s, memory 1024 MiB. The answer can reach about N^2/2 = 2e10, which is fine in Python ints.

## 2. Observations
L1 (even diameter, D = 2r). Every diameter passes through one centre vertex c, the middle vertex of any diameter path. A pair (u, v) has dist = D iff both u and v are at depth exactly r from c and lie in different branches of c (a branch = the component of T - c containing one neighbour of c). Reason: if the path u..v passes through c, its length is depth(u) + depth(v), which is at most 2r with equality iff both depths are r. If it avoids c, it lies inside one branch, whose depth from c is at most r - 1, so its length is at most 2r - 2 < D.

L2 (odd diameter, D = 2r + 1). There is a centre edge (a, b) on every diameter, with a at distance r from one diameter end and b at distance r from the other. Let the a-side be the component containing a after removing edge (a, b). Every vertex on the a-side is within distance r of a, and the same holds for b on the b-side (otherwise a longer path would exist). A pair has dist = D iff u is on the a-side at depth r from a and v is on the b-side at depth r from b. Reason: a pair on one side has length at most 2r; a crossing pair has length d_a + 1 + d_b with d_a, d_b <= r, so it equals 2r + 1 iff d_a = d_b = r.

L3 (counting). Even case: let tot[col] be the number of depth-r vertices of colour col, and k[branch][col] the same count within one branch. Answer = sum over col of C(tot[col], 2) minus sum over (branch, col) of C(k[branch][col], 2). Odd case: answer = sum over col of cntA[col] * cntB[col], where cntA counts depth-r vertices of the a-side and cntB those of the b-side.

## 3. Algorithm
1. Read all input with sys.stdin.buffer.read().split(). Build adjacency lists. The colours are the last N tokens.
2. BFS from vertex 1, take the farthest vertex x. BFS from x with parent array, take the farthest vertex y. D = dist(x, y).
3. Recover the path y -> x through the parent array (D + 1 vertices, P[0..D]).
4. If D is even: r = D / 2, c = P[r]. BFS from c, tracking for each vertex the branch id (the neighbour of c it descends from). Collect the depth-r vertices. Count tot[col] and per-branch counts; apply L3.
5. If D is odd: r = (D - 1) / 2, a = P[r], b = P[r + 1]. BFS from a with b pre-marked as visited; count colours of depth-r vertices into cntA. Symmetrically BFS from b with a pre-marked, count into cntB. Answer = sum cntA[col] * cntB[col].
6. Print the answer.

Time O(N), memory O(N). About 4 BFS passes. Use plain lists indexed by vertex and colour (size N + 1), not dicts, for speed. For the even case, process each branch's depth-r list separately (or use key branch * (N + 1) + col in one dict).

## 4. Sample walk-throughs
Sample 1 (N = 5; edges 1-2, 2-3, 2-4, 4-5; colours C = 2 1 3 1 2). BFS from 1 gives farthest x = 5 (dist 3). BFS from 5 gives y = 1 (dist 3). D = 3, odd. Path 5-4-2-1, so r = 1, a = P[1] = 4, b = P[2] = 2. a-side {4, 5}: depth-1 vertices from 4 = {5}, colour 2, so cntA = {2: 1}. b-side {2, 1, 3}: depth-1 vertices from 2 = {1, 3}, colours 2 and 3, so cntB = {2: 1, 3: 1}. Answer = 1 * 1 (colour 2) = 1. Matches the expected output 1, the pair (1, 5).

Sample 2 (N = 8; edges 3-2, 5-8, 2-7, 8-1, 2-8, 1-4, 6-5; colours 2 1 5 2 6 5 2 5). Diameter D = 4 (e.g. 4-1-8-5-6), even, r = 2, centre c = 8. Depth-2 vertices: 4 (branch via 1, colour 2), 3 and 7 (branch via 2, colours 5 and 2), 6 (branch via 5, colour 5). tot: colour 2 -> {4, 7}, colour 5 -> {3, 6}. Sum C(2,2) + C(2,2) = 2. No pair lies inside one branch with the same colour, so nothing is subtracted. Answer 2, matching (3, 6) and (4, 7).

## 5. Tricky cases
- N = 2: D = 1 (odd), r = 0, a and b are the depth-0 vertices. Answer = [C_a == C_b]. The BFS must still treat b as blocked when expanding from a.
- Many leaves at depth r inside one branch (star-like trees): the per-branch subtraction must be done per (branch, colour), not per colour alone.
- Several diameters with different endpoints: any x, y found by the double BFS is fine; the centre argument holds for every diameter.
- The parent array must come from the BFS started at x, so that the path y -> x is correct.
- All colours equal: the answer is the number of cross-branch pairs, which can be about N^2/8. No overflow issue in Python.
- Output exactly one integer.
